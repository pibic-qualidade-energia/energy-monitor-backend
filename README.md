# Energy Monitor Backend

API do projeto PIBIC para cadastrar dispositivos e receber medições de qualidade de energia enviadas pela placa ESP32.

## Tecnologias

- Python 3.12;
- FastAPI;
- PostgreSQL;
- SQLAlchemy assíncrono;
- Alembic;
- Docker Compose;
- Pytest.

## Funcionalidades implementadas

- health check da API e do PostgreSQL;
- cadastro protegido de dispositivos;
- listagem paginada com pesquisa e filtro por status;
- consulta individual, atualização e reativação de dispositivos;
- desativação lógica sem exclusão do histórico de medições;
- API Key exclusiva para cada placa;
- armazenamento somente do hash da API Key;
- rotação da chave de um dispositivo;
- autenticação das medições pelo cabeçalho `X-API-Key`;
- armazenamento das medições;
- sincronização idempotente de até 500 medições por lote;
- cálculo automático do fator de potência;
- cálculo de potência aparente e potência ativa;
- classificação da tensão de redes nominais de 220 V;
- classificação da frequência;
- prevenção de medições duplicadas por `device_id + sequence`;
- validação obrigatória do fuso horário de `measured_at`;
- consulta paginada de medições;
- filtros por dispositivo e período;
- ordenação cronológica crescente ou decrescente;
- consulta individual de uma medição por UUID;
- índice composto para acelerar consultas por dispositivo e data;
- agregações temporais por 10 minutos, hora e dia;
- médias, mínimos, máximos e contagem de estados para os gráficos do dashboard;
- alinhamento dos intervalos por fuso horário IANA;
- resumo do dashboard com última medição, indicadores gerais e percentuais de conformidade;
- contagem e cobertura da avaliação de anomalias.

## Executar o projeto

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

```powershell
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

Suba a API e o PostgreSQL:

```bash
docker compose up --build
```

O contêiner da API executa automaticamente:

```bash
alembic upgrade head
```

Acesse:

- API: `http://localhost:8000`;
- Swagger: `http://localhost:8000/docs`;
- health check: `http://localhost:8000/api/v1/health`;
- banco de dados: `http://localhost:8000/api/v1/health/database`.

## Autenticação

A API usa duas chaves diferentes:

| Cabeçalho | Finalidade |
|---|---|
| `X-Admin-Key` | Gerenciar dispositivos e consultar medições |
| `X-API-Key` | Autorizar uma placa a enviar medições |

No Swagger, clique em **Authorize** e informe a chave correspondente à operação.

A chave da placa é gerada automaticamente e retornada apenas no cadastro ou na rotação. O banco armazena somente um hash HMAC-SHA256 da chave.

## 1. Cadastrar um dispositivo

```http
POST /api/v1/devices
X-Admin-Key: valor-de-ADMIN_API_KEY
```

```json
{
  "device_id": "ESP32-001",
  "name": "Protótipo principal",
  "nominal_voltage": 220
}
```

Exemplo com `curl`:

```bash
curl -X POST "http://localhost:8000/api/v1/devices" \
  -H "Content-Type: application/json" \
  -H "X-Admin-Key: local-admin-key-change-this-value" \
  -d '{
    "device_id": "ESP32-001",
    "name": "Protótipo principal",
    "nominal_voltage": 220
  }'
```

Resposta resumida:

```json
{
  "device_id": "ESP32-001",
  "api_key_prefix": "em_abcd12345",
  "api_key_created_at": "2026-06-28T15:00:00Z",
  "api_key": "em_chave-completa-retornada-uma-unica-vez"
}
```

> Copie a `api_key` imediatamente. Ela não pode ser recuperada depois, apenas substituída por uma nova.

## 2. Listar dispositivos

```http
GET /api/v1/devices
X-Admin-Key: valor-de-ADMIN_API_KEY
```

Parâmetros opcionais:

| Parâmetro | Descrição |
|---|---|
| `search` | Pesquisa parcial por `device_id` ou nome |
| `is_active` | Filtra por `true` ou `false` |
| `page` | Página, iniciando em `1` |
| `page_size` | Itens por página, entre `1` e `100` |
| `sort_order` | Ordenação por criação: `asc` ou `desc` |

```bash
curl -G "http://localhost:8000/api/v1/devices" \
  -H "X-Admin-Key: local-admin-key-change-this-value" \
  --data-urlencode "search=ESP32" \
  --data-urlencode "is_active=true" \
  --data-urlencode "page=1" \
  --data-urlencode "page_size=20"
```

A resposta contém `items` e os metadados de paginação `total_items`, `total_pages`, `has_next` e `has_previous`.

## 3. Consultar um dispositivo

```http
GET /api/v1/devices/ESP32-001
X-Admin-Key: valor-de-ADMIN_API_KEY
```

```bash
curl "http://localhost:8000/api/v1/devices/ESP32-001" \
  -H "X-Admin-Key: local-admin-key-change-this-value"
```

A API retorna o cadastro, o status e somente o prefixo visível da API Key. A chave completa nunca é recuperada do banco.

## 4. Atualizar ou reativar um dispositivo

```http
PATCH /api/v1/devices/ESP32-001
X-Admin-Key: valor-de-ADMIN_API_KEY
```

```json
{
  "name": "Medidor do laboratório",
  "is_active": true
}
```

É possível atualizar `name`, `nominal_voltage` e `is_active`. O `device_id` permanece imutável para preservar a associação com as medições. Para reativar uma placa desativada, envie `{"is_active": true}`.

## 5. Desativar um dispositivo sem apagar o histórico

```http
DELETE /api/v1/devices/ESP32-001
X-Admin-Key: valor-de-ADMIN_API_KEY
```

Essa operação realiza uma exclusão lógica: define `is_active` como `false`, mantém o cadastro e preserva todas as medições. Uma placa inativa recebe `403` ao tentar enviar novos registros.

A operação é idempotente. Desativar novamente um dispositivo já inativo não remove dados nem gera erro.

## 6. Rotacionar a API Key de uma placa

Use esta operação quando a chave tiver sido perdida ou comprometida:

```http
POST /api/v1/devices/ESP32-001/rotate-api-key
X-Admin-Key: valor-de-ADMIN_API_KEY
```

```bash
curl -X POST \
  "http://localhost:8000/api/v1/devices/ESP32-001/rotate-api-key" \
  -H "X-Admin-Key: local-admin-key-change-this-value"
```

A chave anterior deixa de funcionar assim que a nova é gerada.

### Bancos atualizados a partir da versão 0.2.0

Dispositivos cadastrados antes da autenticação ficam sem chave. Execute a rota de rotação para cada um deles antes de enviar novas medições.

## 7. Enviar uma medição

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

Exemplo com `curl`:

```bash
curl -X POST "http://localhost:8000/api/v1/measurements" \
  -H "Content-Type: application/json" \
  -H "X-API-Key: em_chave-da-placa" \
  -d '{
    "device_id": "ESP32-001",
    "sequence": 1,
    "measured_at": "2026-06-28T10:30:00-03:00",
    "voltage_rms": 221.7,
    "current_rms": 2.35,
    "frequency_hz": 60.02,
    "phase_angle_deg": 18.4,
    "firmware_version": "1.0.0"
  }'
```

Resposta esperada:

```json
{
  "id": "d0ee9784-30b7-4ef3-b75e-50ae3dc7ef96",
  "device_id": "ESP32-001",
  "sequence": 1,
  "measured_at": "2026-06-28T10:30:00-03:00",
  "voltage_rms": 221.7,
  "current_rms": 2.35,
  "frequency_hz": 60.02,
  "phase_angle_deg": 18.4,
  "power_factor": 0.948877,
  "apparent_power_va": 520.995,
  "active_power_w": 494.3597,
  "voltage_status": "adequate",
  "frequency_status": "adequate",
  "anomaly_status": "not_evaluated",
  "firmware_version": "1.0.0",
  "created_at": "2026-06-28T13:30:01Z"
}
```

## 8. Sincronizar medições em lote

Quando a ESP32 estiver sem internet, ela pode manter as medições em uma fila local e sincronizá-las quando a conexão retornar.

```http
POST /api/v1/measurements/batch
X-API-Key: chave-gerada-para-a-placa
```

```json
{
  "device_id": "ESP32-001",
  "measurements": [
    {
      "sequence": 100,
      "measured_at": "2026-06-28T10:30:00-03:00",
      "voltage_rms": 221.7,
      "current_rms": 2.35,
      "frequency_hz": 60.02,
      "phase_angle_deg": 18.4,
      "firmware_version": "1.0.0"
    },
    {
      "sequence": 101,
      "measured_at": "2026-06-28T10:30:15-03:00",
      "voltage_rms": 220.9,
      "current_rms": 2.28,
      "frequency_hz": 60.01,
      "phase_angle_deg": 17.9,
      "firmware_version": "1.0.0"
    }
  ]
}
```

O lote aceita de `1` até `500` medições do mesmo dispositivo. Cada `sequence` deve aparecer apenas uma vez dentro do JSON.

A operação é idempotente. Caso uma sequência já esteja armazenada, ela não é inserida novamente e retorna o status `duplicate`, sem causar falha no restante do lote. Isso permite repetir uma sincronização quando a placa não souber se a resposta anterior chegou.

Resposta resumida:

```json
{
  "device_id": "ESP32-001",
  "received_count": 2,
  "created_count": 1,
  "duplicate_count": 1,
  "items": [
    {
      "sequence": 100,
      "status": "duplicate",
      "measurement": {
        "id": "d0ee9784-30b7-4ef3-b75e-50ae3dc7ef96",
        "device_id": "ESP32-001",
        "sequence": 100
      }
    },
    {
      "sequence": 101,
      "status": "created",
      "measurement": {
        "id": "e2dc5593-7d09-48ac-9b16-8943f147c3ce",
        "device_id": "ESP32-001",
        "sequence": 101
      }
    }
  ]
}
```

A placa pode remover da fila local os itens com status `created` ou `duplicate`, pois nos dois casos a medição já está preservada no servidor.

Exemplo com `curl`:

```bash
curl -X POST "http://localhost:8000/api/v1/measurements/batch" \
  -H "Content-Type: application/json" \
  -H "X-API-Key: em_chave-da-placa" \
  -d '{
    "device_id": "ESP32-001",
    "measurements": [
      {
        "sequence": 100,
        "measured_at": "2026-06-28T10:30:00-03:00",
        "voltage_rms": 221.7,
        "current_rms": 2.35,
        "frequency_hz": 60.02,
        "phase_angle_deg": 18.4,
        "firmware_version": "1.0.0"
      }
    ]
  }'
```

## 9. Consultar medições

A consulta é protegida por `X-Admin-Key` e retorna os registros paginados.

```http
GET /api/v1/measurements
X-Admin-Key: valor-de-ADMIN_API_KEY
```

Parâmetros disponíveis:

| Parâmetro | Obrigatório | Descrição |
|---|---:|---|
| `device_id` | não | Filtra pelo identificador externo da placa |
| `start_at` | não | Início inclusivo do período em ISO 8601 com fuso |
| `end_at` | não | Fim inclusivo do período em ISO 8601 com fuso |
| `page` | não | Página, iniciando em `1` |
| `page_size` | não | Registros por página, de `1` até `100` |
| `sort_order` | não | `asc` ou `desc`; padrão `desc` |

Exemplo:

```bash
curl -G "http://localhost:8000/api/v1/measurements" \
  -H "X-Admin-Key: local-admin-key-change-this-value" \
  --data-urlencode "device_id=ESP32-001" \
  --data-urlencode "start_at=2026-06-01T00:00:00-03:00" \
  --data-urlencode "end_at=2026-06-30T23:59:59-03:00" \
  --data-urlencode "page=1" \
  --data-urlencode "page_size=50" \
  --data-urlencode "sort_order=desc"
```

Resposta resumida:

```json
{
  "items": [],
  "page": 1,
  "page_size": 50,
  "total_items": 0,
  "total_pages": 0,
  "has_next": false,
  "has_previous": false
}
```

Datas sem fuso horário são rejeitadas. Quando os dois limites forem enviados, `start_at` não pode ser posterior a `end_at`.

## 10. Consultar agregações temporais

A rota abaixo prepara os dados para gráficos, reduzindo várias medições brutas em janelas de tempo.

```http
GET /api/v1/measurements/aggregates
X-Admin-Key: valor-de-ADMIN_API_KEY
```

Parâmetros:

| Parâmetro | Obrigatório | Descrição |
|---|---:|---|
| `device_id` | sim | Identificador externo da placa |
| `start_at` | sim | Início inclusivo em ISO 8601 com fuso |
| `end_at` | sim | Fim inclusivo em ISO 8601 com fuso |
| `interval` | não | `10m`, `1h` ou `1d`; padrão `10m` |
| `timezone` | não | Fuso IANA para alinhar os intervalos; padrão `America/Araguaina` |

Exemplo:

```bash
curl -G "http://localhost:8000/api/v1/measurements/aggregates" \
  -H "X-Admin-Key: local-admin-key-change-this-value" \
  --data-urlencode "device_id=ESP32-001" \
  --data-urlencode "start_at=2026-06-01T00:00:00-03:00" \
  --data-urlencode "end_at=2026-06-30T23:59:59-03:00" \
  --data-urlencode "interval=1h" \
  --data-urlencode "timezone=America/Araguaina"
```

Cada item retorna:

- início e fim da janela;
- quantidade de amostras;
- média, mínimo e máximo de tensão, corrente, frequência, fator de potência, potência aparente e potência ativa;
- quantidade de leituras de tensão adequada, precária e crítica;
- quantidade de leituras de frequência adequada e fora da faixa.

Resposta resumida:

```json
{
  "device_id": "ESP32-001",
  "interval": "1h",
  "timezone": "America/Araguaina",
  "start_at": "2026-06-01T00:00:00-03:00",
  "end_at": "2026-06-30T23:59:59-03:00",
  "total_buckets": 1,
  "total_samples": 240,
  "items": [
    {
      "bucket_start": "2026-06-01T03:00:00Z",
      "bucket_end": "2026-06-01T04:00:00Z",
      "sample_count": 240,
      "voltage_rms": {
        "average": 220.7,
        "minimum": 218.9,
        "maximum": 222.1
      },
      "voltage_status_counts": {
        "adequate": 238,
        "precarious": 2,
        "critical": 0
      }
    }
  ]
}
```

Intervalos diários respeitam o fuso informado. Um fuso inválido retorna `422`.

## 11. Consultar o resumo do dashboard

A rota reúne, em uma única resposta, os principais dados necessários para os cards e indicadores do dashboard.

```http
GET /api/v1/dashboard/summary
X-Admin-Key: valor-de-ADMIN_API_KEY
```

Parâmetros:

| Parâmetro | Obrigatório | Descrição |
|---|---:|---|
| `device_id` | sim | Identificador externo da placa |
| `start_at` | não | Início inclusivo em ISO 8601 com fuso |
| `end_at` | não | Fim inclusivo em ISO 8601 com fuso |

Quando o período não for informado, a API considera automaticamente as últimas 24 horas. A última medição retornada representa o registro mais recente do dispositivo, mesmo quando estiver fora do período usado nos indicadores.

Exemplo:

```bash
curl -G "http://localhost:8000/api/v1/dashboard/summary" \
  -H "X-Admin-Key: local-admin-key-change-this-value" \
  --data-urlencode "device_id=ESP32-001" \
  --data-urlencode "start_at=2026-06-27T00:00:00-03:00" \
  --data-urlencode "end_at=2026-06-28T00:00:00-03:00"
```

Resposta resumida:

```json
{
  "device": {
    "device_id": "ESP32-001",
    "name": "Protótipo principal",
    "nominal_voltage": 220,
    "is_active": true
  },
  "period": {
    "start_at": "2026-06-27T00:00:00-03:00",
    "end_at": "2026-06-28T00:00:00-03:00"
  },
  "latest_measurement": {
    "device_id": "ESP32-001",
    "sequence": 240,
    "voltage_rms": 220.7,
    "frequency_hz": 60.0,
    "anomaly_status": "not_evaluated"
  },
  "indicators": {
    "total_samples": 240,
    "voltage_rms": {
      "average": 220.5,
      "minimum": 218.9,
      "maximum": 233.2
    },
    "active_power_w": {
      "average": 502.7,
      "minimum": 100.0,
      "maximum": 1080.0
    }
  },
  "compliance": {
    "voltage": {
      "adequate": {"count": 230, "percentage": 95.83},
      "precarious": {"count": 8, "percentage": 3.33},
      "critical": {"count": 2, "percentage": 0.83}
    },
    "frequency": {
      "adequate": {"count": 238, "percentage": 99.17},
      "out_of_range": {"count": 2, "percentage": 0.83}
    }
  },
  "anomalies": {
    "anomaly_count": 0,
    "normal_count": 0,
    "not_evaluated_count": 240,
    "unknown_count": 0,
    "evaluated_count": 0,
    "anomaly_percentage": 0.0,
    "evaluation_coverage_percentage": 0.0
  }
}
```

Enquanto o modelo de Machine Learning não for integrado, as novas medições permanecem com `anomaly_status` igual a `not_evaluated`. Por isso, a contagem de anomalias será zero e a cobertura de avaliação também será zero.

## 12. Consultar uma medição por ID

```http
GET /api/v1/measurements/{measurement_id}
X-Admin-Key: valor-de-ADMIN_API_KEY
```

Exemplo:

```bash
curl "http://localhost:8000/api/v1/measurements/d0ee9784-30b7-4ef3-b75e-50ae3dc7ef96" \
  -H "X-Admin-Key: local-admin-key-change-this-value"
```


## Exemplo no firmware ESP32

A chave deve ser enviada no cabeçalho da requisição HTTP:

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
|---|---|
| Adequada | 202 V até 231 V |
| Precária | 191 V até abaixo de 202 V, ou acima de 231 V até 233 V |
| Crítica | abaixo de 191 V ou acima de 233 V |

Para a frequência, a implementação inicial considera adequada a faixa entre `59,9 Hz` e `60,1 Hz`.

## Erros esperados

| Código | Situação |
|---|---|
| `401` | Chave ausente ou inválida |
| `403` | O dispositivo está inativo |
| `404` | Dispositivo ou medição não encontrada |
| `409` | Dispositivo duplicado ou sequência repetida no envio individual |
| `422` | JSON inválido ou campo fora da faixa aceita |

## Testar

```bash
docker compose exec api pytest
```

## Verificar o código

```bash
docker compose exec api ruff check .
```

## Migrações

Migrações existentes:

```text
migrations/versions/20260628_0001_create_devices_measurements.py
migrations/versions/20260628_0002_add_device_api_keys.py
migrations/versions/20260628_0003_add_measurement_query_index.py
```

Aplicar manualmente:

```bash
docker compose exec api alembic upgrade head
```

Criar uma migration após futuras alterações nos modelos:

```bash
docker compose exec api alembic revision --autogenerate -m "descricao da alteracao"
```

## Estrutura

```text
app/
├── api/v1/endpoints/
│   ├── dashboard.py
│   ├── devices.py
│   ├── health.py
│   └── measurements.py
├── core/
│   ├── config.py
│   └── security.py
├── db/
├── models/
│   ├── device.py
│   └── measurement.py
├── repositories/
│   ├── device.py
│   └── measurement.py
├── schemas/
│   ├── dashboard.py
│   ├── device.py
│   └── measurement.py
├── services/
│   ├── dashboard.py
│   ├── device.py
│   ├── electrical_metrics.py
│   ├── errors.py
│   └── measurement.py
└── main.py
```

## Situação do MVP

Com o envio em lote, o núcleo planejado da API está concluído: cadastro e autenticação das placas, coleta individual e offline, consultas, agregações e resumo para o dashboard.

As próximas etapas deixam de ser novos endpoints essenciais e passam a ser validação e entrega do sistema:

1. integrar o firmware real da ESP32;
2. testar perda de conexão, reenvio e sincronização da fila local;
3. executar testes de carga e revisar logs;
4. configurar HTTPS, CORS, backup e segredos de produção;
5. realizar o deploy;
6. coletar dados reais e integrar o modelo de Machine Learning.
