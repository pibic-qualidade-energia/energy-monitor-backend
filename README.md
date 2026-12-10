# EnergiaLab — Backend

API do projeto EnergiaLab para cadastrar dispositivos e receber medições de
qualidade da energia elétrica enviadas pela placa ESP32.

> Parte do projeto **EnergiaLab** — plataforma inteligente para
> monitoramento, análise e visualização de parâmetros de qualidade da energia
> elétrica utilizando dispositivo de baixo custo.

## Tecnologias

- Python 3.12
- FastAPI
- PostgreSQL 17
- SQLAlchemy assíncrono
- Alembic
- Docker Compose
- Pytest e Ruff

## Funcionalidades

- Health check da API e do PostgreSQL
- Cadastro protegido de dispositivos, com listagem paginada, pesquisa e
  filtro por status
- API Key exclusiva por placa, armazenada somente como hash HMAC-SHA256, com
  rotação de chave
- Desativação lógica de dispositivos, sem apagar o histórico de medições
- Recebimento de medições individuais e em lote (até 500 por lote), com
  sincronização idempotente e prevenção de duplicadas (`device_id + sequence`)
- Cálculo automático de fator de potência, potência aparente e potência ativa
- Classificação de tensão (redes nominais de 220 V) e de frequência
- Consulta paginada de medições, com filtros por dispositivo e período
- Agregações temporais por 10 minutos, hora e dia
- Resumo do dashboard com última medição, indicadores e percentuais de
  conformidade

## Como rodar

Crie o arquivo de ambiente:

```bash
cp .env.example .env
```

No PowerShell:

```powershell
Copy-Item .env.example .env
```

Antes de publicar a API, altere no `.env`:

```env
ADMIN_API_KEY=uma-chave-administrativa-forte
API_KEY_PEPPER=um-segredo-aleatorio-com-pelo-menos-32-caracteres
```

Uma forma de gerar valores seguros com Python:

```bash
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

Suba a API e o PostgreSQL:

```bash
docker compose up --build
```

O contêiner da API executa `alembic upgrade head` automaticamente.

Acesse:

- API: `http://localhost:8000`
- Swagger: `http://localhost:8000/docs`
- Health check: `http://localhost:8000/api/v1/health`
- Health do banco: `http://localhost:8000/api/v1/health/database`

## Autenticação

A API usa duas chaves diferentes:

| Cabeçalho | Finalidade |
| --- | --- |
| `X-Admin-Key` | Gerenciar dispositivos e consultar medições |
| `X-API-Key` | Autorizar uma placa a enviar medições |

No Swagger, clique em **Authorize** e informe a chave correspondente à
operação.

A chave da placa é gerada automaticamente e retornada apenas no cadastro ou
na rotação. O banco armazena somente um hash HMAC-SHA256 da chave — copie a
`api_key` imediatamente, pois ela não pode ser recuperada depois, apenas
substituída por uma nova.

## Endpoints

Base: `/api/v1`

| Método | Rota | Descrição |
| --- | --- | --- |
| `GET` | `/health` | Health check da API |
| `GET` | `/health/database` | Health check do PostgreSQL |
| `POST` | `/devices` | Cadastrar dispositivo |
| `GET` | `/devices` | Listar dispositivos (paginado, com pesquisa e filtro) |
| `GET` | `/devices/{device_id}` | Consultar um dispositivo |
| `PATCH` | `/devices/{device_id}` | Atualizar ou reativar um dispositivo |
| `DELETE` | `/devices/{device_id}` | Desativar um dispositivo (exclusão lógica) |
| `POST` | `/devices/{device_id}/rotate-api-key` | Rotacionar a API Key de uma placa |
| `POST` | `/measurements` | Enviar uma medição |
| `POST` | `/measurements/batch` | Sincronizar medições em lote (1 a 500) |
| `GET` | `/measurements` | Consultar medições (paginado, com filtros) |
| `GET` | `/measurements/{measurement_id}` | Consultar uma medição por UUID |
| `GET` | `/measurements/aggregates` | Agregações temporais (`10m`, `1h` ou `1d`) |
| `GET` | `/dashboard/summary` | Resumo do dashboard |

### Enviar uma medição

```http
POST /api/v1/measurements
X-API-Key: chave-gerada-para-a-placa
```

```json
{
  "device_id": "ESP32-001",
  "sequence": 1,
  "measured_at": "2026-06-28T10:30:00-03:00",
  "voltage_rms": 221.7,
  "current_rms": 2.35,
  "frequency_hz": 60.02,
  "phase_angle_deg": 18.4,
  "firmware_version": "1.0.0"
}
```

A resposta inclui os valores calculados (`power_factor`, `apparent_power_va`,
`active_power_w`) e as classificações (`voltage_status`, `frequency_status`,
`anomaly_status`). Datas sem fuso horário são rejeitadas.

### Exemplo no firmware ESP32

```cpp
HTTPClient http;
http.begin(apiUrl);
http.addHeader("Content-Type", "application/json");
http.addHeader("X-API-Key", deviceApiKey);

int statusCode = http.POST(jsonPayload);
http.end();
```

Evite registrar a chave completa no monitor serial ou enviá-la dentro do JSON.

## Classificação inicial

Para redes nominais de 220 V:

| Situação | Faixa |
| --- | --- |
| Adequada | 202 V até 231 V |
| Precária | 191 V até abaixo de 202 V, ou acima de 231 V até 233 V |
| Crítica | abaixo de 191 V ou acima de 233 V |

Para a frequência, a implementação inicial considera adequada a faixa entre
`59,9 Hz` e `60,1 Hz`.

## Erros esperados

| Código | Situação |
| --- | --- |
| `401` | Chave ausente ou inválida |
| `403` | O dispositivo está inativo |
| `404` | Dispositivo ou medição não encontrada |
| `409` | Dispositivo duplicado ou sequência repetida no envio individual |
| `422` | JSON inválido ou campo fora da faixa aceita |

## Testes e qualidade

```bash
docker compose exec api pytest
docker compose exec api ruff check .
```

## Migrações

Aplicar manualmente:

```bash
docker compose exec api alembic upgrade head
```

Criar uma migration após alterar os modelos:

```bash
docker compose exec api alembic revision --autogenerate -m "descricao da alteracao"
```

## Estrutura

```text
app/
├── api/v1/endpoints/   # dashboard, devices, health, measurements
├── core/               # config, security
├── db/                 # base, session
├── models/             # device, measurement
├── repositories/       # acesso ao banco
├── schemas/            # validação de entrada e saída
├── services/           # regras de negócio e cálculos elétricos
└── main.py
migrations/             # Alembic
tests/                  # Pytest
postman/                # collection e environment da API
```

## Situação do projeto

O núcleo planejado da API está concluído: cadastro e autenticação das
placas, coleta individual e offline, consultas, agregações e resumo para o
dashboard.

Próximas etapas:

1. integrar o firmware real da ESP32;
2. testar perda de conexão, reenvio e sincronização da fila local;
3. executar testes de carga e revisar logs;
4. configurar HTTPS, CORS, backup e segredos de produção;
5. realizar o deploy;
6. coletar dados reais e integrar o modelo de Machine Learning.

## Repositórios do projeto

- [energy-monitor-backend](https://github.com/pibic-qualidade-energia/energy-monitor-backend) — API FastAPI (este repositório)
- [energy-monitor-simulator](https://github.com/pibic-qualidade-energia/energy-monitor-simulator) — simulador da placa ESP32
- [energy-monitor-dashboard](https://github.com/pibic-qualidade-energia/energy-monitor-dashboard) — dashboard em Next.js

## Sobre o projeto

Projeto de iniciação científica (PIBIC) **“Plataforma inteligente para
monitoramento, análise e visualização de parâmetros de qualidade da energia
elétrica utilizando dispositivo de baixo custo”**, desenvolvido no Centro
Universitário Católica do Tocantins (UniCatólica-TO), em Palmas-TO, com
vigência de 2025 a 2026.

- Orientador: Neuton Pereira Melo Junior
- Linha de pesquisa: Engenharia de Software

## Licença

MIT — veja o arquivo [LICENSE](LICENSE).
