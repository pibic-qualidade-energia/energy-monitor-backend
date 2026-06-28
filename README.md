# Energy Monitor Backend

API do projeto PIBIC para cadastrar dispositivos e receber medições de qualidade de energia enviadas pela placa ESP32.

## Tecnologias

- Python 3.12
- FastAPI
- PostgreSQL
- SQLAlchemy assíncrono
- Alembic
- Docker Compose
- Pytest

## Funcionalidades implementadas

- Health check da API e do PostgreSQL;
- cadastro de dispositivos;
- armazenamento das medições;
- cálculo automático do fator de potência;
- cálculo de potência aparente e potência ativa;
- classificação da tensão de redes nominais de 220 V;
- classificação da frequência;
- prevenção de medições duplicadas pela combinação `device_id + sequence`;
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

Suba a API e o PostgreSQL:

```bash
docker compose up --build
```

O contêiner da API executa automaticamente:

```bash
alembic upgrade head
```

Acesse:

- API: `http://localhost:8000`
- Swagger: `http://localhost:8000/docs`
- Health check: `http://localhost:8000/api/v1/health`
- Banco de dados: `http://localhost:8000/api/v1/health/database`

## 1. Cadastrar um dispositivo

Antes de enviar medições, cadastre a placa:

```http
POST /api/v1/devices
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
  -d '{
    "device_id": "ESP32-001",
    "name": "Protótipo principal",
    "nominal_voltage": 220
  }'
```

## 2. Enviar uma medição

```http
POST /api/v1/measurements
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
| `404` | O dispositivo ainda não foi cadastrado |
| `403` | O dispositivo está inativo |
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

A primeira migration já está criada em:

```text
migrations/versions/20260628_0001_create_devices_measurements.py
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

Adicionar autenticação por API Key para garantir que apenas placas cadastradas possam enviar medições.
