# Cardiac GPT Backend

## Setup

### 1. Environment Configuration

Copy the example environment file and configure it:

```bash
cp ../.env.example ../.env
```

**Required environment variables:**

- `SECRET_KEY` - JWT signing key (generate with `openssl rand -hex 32`)
- `DATABASE_URL` - PostgreSQL connection string
- `LLM_PROVIDER` - AI provider (`anthropic` or `openai`)
- `ANTHROPIC_API_KEY` or `OPENAI_API_KEY` - Based on your provider choice

### 2. Install Dependencies

```bash
pip install -r requirements.txt
```

### 3. Initialize Database

```bash
python init_database.py
```

### 4. Run the Server

```bash
uvicorn main:app --reload --port 8000
```

## Security Notes

⚠️ **The application will not start without a valid `SECRET_KEY`** - this is a security feature to prevent using default/weak keys in production.
