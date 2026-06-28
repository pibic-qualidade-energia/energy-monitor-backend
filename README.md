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
- validação obrigatória do fuso horário de `measured_at`.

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
| `X-Admin-Key` | Cadastrar dispositivos e rotacionar suas chaves |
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
| `404` | O dispositivo ainda não foi cadastrado |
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

Criar os endpoints de consulta das medições, com paginação, filtros por dispositivo e período, para alimentar o dashboard.
