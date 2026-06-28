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
- API Key exclusiva para cada placa;
- armazenamento somente do hash da API Key;
- rotação da chave de um dispositivo;
- autenticação das medições pelo cabeçalho `X-API-Key`;
- armazenamento das medições;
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
- alinhamento dos intervalos por fuso horário IANA.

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

## 2. Enviar uma medição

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

## 3. Rotacionar a API Key de uma placa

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

## 4. Consultar medições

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

## 5. Consultar agregações temporais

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

## 6. Consultar uma medição por ID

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
| `409` | Dispositivo duplicado ou sequência de medição repetida |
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
│   ├── device.py
│   └── measurement.py
├── services/
│   ├── device.py
│   ├── electrical_metrics.py
│   ├── errors.py
│   └── measurement.py
└── main.py
```

## Próxima implementação

Criar um endpoint de resumo do dashboard com última medição, indicadores do período, percentuais de conformidade e contagem de anomalias.
