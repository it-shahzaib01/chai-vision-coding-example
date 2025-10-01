# Mini Order Processing System

A FastAPI-based order processing system with background task processing and rate limiting.

## Structure

```
src/
├── orders/
│   ├── router.py
│   ├── schemas.py
│   ├── models.py
│   ├── service.py
│   ├── repository.py
│   ├── serializers.py
│   ├── dependencies.py
│   ├── exceptions.py
│   ├── constants.py
│   ├── config.py
│   └── tasks.py
├── core/
│   ├── config.py
│   ├── database.py
│   ├── exceptions.py
│   ├── dependencies.py
│   └── middleware.py
└── main.py
```

## Features

- RESTful API for order management
- Background processing with worker queue
- Rate limiting (5 orders/vendor/minute)
- SQLite with SQLAlchemy
- Input validation and error handling
- Duplicate order prevention

## API Endpoints

- **POST** `/api/v1/orders/` - Create order (returns 201, queues for processing)
- **GET** `/api/v1/orders/{vendor_id}` - List vendor orders (sorted by priority, then newest)
- **GET** `/api/v1/orders/summary/{vendor_id}` - Get order summary (counts)
- **GET** `/api/v1/orders/status/{order_id}` - Check order status
- **GET** `/health` - Basic health check

## Setup

1. **Install dependencies:**

```bash
make install
```

2. **Run migrations:**

```bash
make migrate
```

3. **Start server:**

```bash
make run
```

## Testing

```bash
make test
```

## Example Requests

### Create Order

```bash
curl -X POST "http://localhost:8000/api/v1/orders/" \
  -H "Content-Type: application/json" \
  -d '{
    "order_id": "ORD-1001",
    "vendor_id": "VENDOR-ACME",
    "items": [
      {"name": "Widget A", "quantity": 2, "price": 19.99},
      {"name": "Widget B", "quantity": 1, "price": 9.50}
    ],
    "priority": true,
    "address_line1": "123 Market St",
    "city": "San Francisco",
    "state": "CA",
    "postal_code": "94105",
    "country": "USA"
  }'
```

### List Vendor Orders

```bash
curl "http://localhost:8000/api/v1/orders/VENDOR-ACME?limit=10&offset=0&priority=true"
```

### Get Order Summary

```bash
curl "http://localhost:8000/api/v1/orders/summary/VENDOR-ACME"
```

### Check Order Status

```bash
curl "http://localhost:8000/api/v1/orders/status/ORD-1001"
```

## Configuration

Create `.env` file (optional - defaults work for local dev):

```env
PROJECT_NAME="Mini Order Processing System"
VERSION="1.0.0"
ENVIRONMENT="development"
DEBUG=true
DATABASE_URL="sqlite+aiosqlite:///./orders.db"
DB_ECHO=false
API_V1_STR="/api/v1"
BACKEND_CORS_ORIGINS=["*"]
RATE_LIMIT_MAX_REQUESTS=5
RATE_LIMIT_WINDOW_MINUTES=1
WORKER_CONCURRENCY=5
```

## Docker

```bash
# Build and run
docker-compose up -d --build

# View logs
docker-compose logs -f

# Stop
docker-compose down
```

## Development

```bash
# Install dependencies
make install

# Run tests
make test

# Start dev server
make run

# Run migrations
make migrate
```

## Error Handling

- **409 Conflict**: Duplicate order (same order_id + vendor_id)
- **422 Unprocessable Entity**: Invalid input data
- **404 Not Found**: Order or vendor not found
- **429 Too Many Requests**: Rate limit exceeded (5 orders/vendor/minute)
- **500 Internal Server Error**: Server error
