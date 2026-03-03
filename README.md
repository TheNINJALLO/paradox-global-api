# Paradox Global Ban API

Centralized ban, flag, and violation sharing for **Paradox AntiCheat** servers.

All servers running the Paradox plugin connect to this API to share bans, high-risk players, and violation evidence globally.

## Quick Start

### 1. Install Dependencies

```bash
pip install -r requirements.txt
```

### 2. Run the Server

```bash
python run.py
```

The server starts on port **8090** by default although this is configurable.

- **Dashboard**: http://localhost:8090/
- **API Docs**: http://localhost:8090/docs
- **Health Check**: http://localhost:8090/api/health

### 3. Get Your Admin Key

On first run, an admin key is auto-generated and saved to `data/.admin_key`. This key is printed on startup and is required for:
- Viewing stats
- Accessing the dashboard search
- Manual server registration

### 4. Server Onboarding (Automatic)

Servers can **self-register** without needing the admin key. Just point your Paradox plugin at the API URL and it handles the rest:

```toml
[global_database]
enabled = true
api_url = "http://your-api-host:8090"
sync_interval = 300
```

On first connect, the plugin calls `POST /api/servers/self-register` with its server name. The API returns a unique API key which the plugin stores locally. No manual steps needed.

Self-registration is rate-limited to **5 registrations per IP per hour** to prevent abuse.

### 5. Manual Server Registration (Admin)

You can still manually register servers using the admin key:

```bash
curl -X POST http://localhost:8090/api/servers/register \
  -H "Content-Type: application/json" \
  -H "X-API-Key: YOUR_ADMIN_KEY" \
  -d '{"name": "My Server"}'
```

Response includes a unique API key for that server — **save it, it cannot be retrieved later**.

## API Endpoints

### Authentication
All endpoints require `X-API-Key` header — either the admin master key or a server's API key.

### Servers
| Method | Endpoint | Auth | Description |
|--------|----------|------|-------------|
| POST | `/api/servers/self-register` | None | Auto-register a server (rate-limited) |
| POST | `/api/servers/register` | Admin | Manually register a server |
| GET | `/api/servers/list` | Admin | List all servers |
| DELETE | `/api/servers/{id}` | Admin | Remove a server |

### Bans
| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/bans` | List active bans (filter by `?category=ban`) |
| GET | `/api/bans/check/{player}` | Check if a player is banned/flagged |
| POST | `/api/bans` | Add a ban |
| DELETE | `/api/bans/{id}` | Remove a ban |

### Flags
| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/flags` | List flagged/high-risk players |
| POST | `/api/flags` | Flag a player |
| GET | `/api/flags/{player}` | Check a player's risk status |

### Reports
| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/report` | Submit a violation report |
| POST | `/api/report/batch` | Submit multiple reports at once |
| GET | `/api/reports/{player}` | Get a player's violation history |

### Sync
| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/sync?since={timestamp}` | Pull all updates since a timestamp |

## Player Categories

| Category | Description | Enforcement |
|----------|-------------|-------------|
| `ban` | Globally banned | Kicked on join across all servers |
| `high_risk` | Suspected cheater | Higher monitoring sensitivity |
| `flagged` | Needs staff attention | Staff notification on join |

## Environment Variables

| Variable | Default | Description |
|----------|---------|-------------|
| `PARADOX_HOST` | `0.0.0.0` | Bind address |
| `PARADOX_PORT` | `8090` | Port number |
| `PARADOX_DEBUG` | `false` | Enable auto-reload |
| `PARADOX_DB_PATH` | `data/global_bans.db` | SQLite database path |
| `PARADOX_ADMIN_KEY` | auto-generated | Master admin API key |
