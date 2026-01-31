# Food Delivery Comparison App 🍕

**Like Expedia, but for food delivery!**

Compare prices, fees, and delivery times across DoorDash, Uber Eats, Grubhub, and Seamless - all in one place. Find the best deal for your favorite restaurants.

## Features

- **Multi-Platform Search**: Search restaurants across 4 major delivery platforms simultaneously
- **Smart Matching**: Automatically identifies the same restaurant across different platforms
- **Price Comparison**: Compare delivery fees, service fees, and total costs
- **Delivery Time Comparison**: See which platform delivers fastest
- **Rating Aggregation**: View ratings and reviews from all platforms
- **Best Deal Recommendations**: Get intelligent recommendations for the best value

## Supported Platforms

| Platform | Status |
|----------|--------|
| DoorDash | ✅ Supported |
| Uber Eats | ✅ Supported |
| Grubhub | ✅ Supported |
| Seamless | ✅ Supported |
| Postmates | 🔜 Coming Soon |
| Caviar | 🔜 Coming Soon |

## Quick Start

### Installation

```bash
# Clone the repository
git clone https://github.com/example/food-crawler.git
cd food-crawler

# Create virtual environment
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install dependencies
pip install -e ".[dev]"

# Copy environment file
cp .env.example .env
```

### Running the API

```bash
# Start the server
python main.py

# Or with uvicorn directly
uvicorn src.api.app:app --reload
```

The API will be available at `http://localhost:8000`

### API Documentation

Once running, visit:
- Swagger UI: `http://localhost:8000/docs`
- ReDoc: `http://localhost:8000/redoc`

## API Usage

### Search Restaurants

```bash
curl -X POST "http://localhost:8000/api/v1/search" \
  -H "Content-Type: application/json" \
  -d '{
    "address": "123 Main St",
    "city": "New York",
    "state": "NY",
    "zip_code": "10001",
    "query": "pizza"
  }'
```

**Response:**
```json
{
  "total_results": 15,
  "platforms_searched": 4,
  "platforms_succeeded": 4,
  "search_time_ms": 1250.5,
  "matched_restaurants": [
    {
      "name": "Joe's Pizza",
      "platforms": ["doordash", "uber_eats", "grubhub"],
      "best_price_platform": "grubhub",
      "lowest_delivery_fee": 0.99,
      "fastest_delivery": "20-30 min",
      "highest_rating": 4.6
    }
  ]
}
```

### Compare a Specific Restaurant

```bash
curl -X POST "http://localhost:8000/api/v1/compare" \
  -H "Content-Type: application/json" \
  -d '{
    "restaurant_name": "Joe'\''s Pizza",
    "address": "123 Main St",
    "city": "New York",
    "state": "NY"
  }'
```

### Compare Order Prices

```bash
curl -X POST "http://localhost:8000/api/v1/compare-order" \
  -H "Content-Type: application/json" \
  -d '{
    "restaurant_name": "Joe'\''s Pizza",
    "address": "123 Main St",
    "city": "New York",
    "state": "NY",
    "items": [
      {"name": "Large Cheese Pizza", "price": 18.99, "quantity": 1},
      {"name": "Garlic Knots", "price": 5.99, "quantity": 1}
    ]
  }'
```

## Project Structure

```
food-crawler/
├── src/
│   ├── api/                 # FastAPI routes and app
│   │   ├── app.py          # Application factory
│   │   └── routes.py       # API endpoints
│   ├── core/               # Core configuration
│   │   └── config.py       # Settings management
│   ├── models/             # Pydantic data models
│   │   ├── platform.py     # Platform definitions
│   │   ├── restaurant.py   # Restaurant models
│   │   ├── menu.py         # Menu and item models
│   │   ├── pricing.py      # Price comparison models
│   │   └── search.py       # Search/result models
│   ├── services/           # Business logic
│   │   ├── base.py         # Base platform service
│   │   ├── aggregator.py   # Multi-platform orchestrator
│   │   ├── matcher.py      # Restaurant matching
│   │   ├── comparison.py   # Price comparison engine
│   │   └── platforms/      # Platform adapters
│   │       ├── doordash.py
│   │       ├── uber_eats.py
│   │       ├── grubhub.py
│   │       └── seamless.py
│   └── utils/              # Utility functions
│       ├── cache.py        # Caching utilities
│       └── geocoding.py    # Address geocoding
├── tests/                  # Test suite
├── main.py                 # Entry point
├── requirements.txt        # Dependencies
└── pyproject.toml         # Project configuration
```

## Configuration

Configure via environment variables or `.env` file:

| Variable | Description | Default |
|----------|-------------|---------|
| `ENVIRONMENT` | Environment (development/production) | development |
| `API_HOST` | API host | 0.0.0.0 |
| `API_PORT` | API port | 8000 |
| `CORS_ORIGINS` | Allowed CORS origins | localhost |
| `CACHE_TTL_SECONDS` | Cache duration | 300 |
| `REDIS_URL` | Redis URL for caching | None |
| `GOOGLE_MAPS_API_KEY` | For geocoding | None |

## How It Works

### 1. Restaurant Matching

The app uses fuzzy matching to identify the same restaurant across platforms:
- Name similarity (using Levenshtein distance)
- Address normalization and comparison
- Cuisine type matching
- Geographic proximity

### 2. Price Comparison

For each matched restaurant, we compare:
- Base delivery fees
- Service fees (percentage or flat)
- Small order fees
- Taxes
- Available promotions

### 3. Recommendations

The recommendation engine considers:
- Total cost (40% weight)
- Delivery time (30% weight)
- Rating (20% weight)
- Active promotions (10% weight)

## Testing

```bash
# Run all tests
pytest

# Run with coverage
pytest --cov=src --cov-report=html

# Run specific test file
pytest tests/test_matcher.py
```

## Development

### Adding a New Platform

1. Create a new service in `src/services/platforms/`
2. Extend `BasePlatformService`
3. Implement required methods:
   - `search_restaurants()`
   - `get_restaurant_details()`
   - `get_menu()`
   - `get_delivery_fee()`
   - `calculate_order_total()`
4. Add to `Platform` enum in `src/models/platform.py`
5. Register in `RestaurantAggregator.PLATFORM_SERVICES`

### Code Style

```bash
# Format code
ruff format .

# Lint
ruff check .

# Type check
mypy src/
```

## Limitations

- **API Access**: Currently uses public endpoints. For production, you'd need official API partnerships
- **Rate Limiting**: Requests are rate-limited to avoid overloading platform APIs
- **Real-time Pricing**: Prices may vary from actual platform prices
- **Menu Accuracy**: Menu items and availability can change frequently

## Roadmap

- [ ] Add Postmates and Caviar support
- [ ] User accounts and saved addresses
- [ ] Order history and favorites
- [ ] Price alerts and notifications
- [ ] Mobile app (React Native)
- [ ] Browser extension
- [ ] Subscription/membership price comparison (DashPass, Uber One, etc.)

## Contributing

Contributions are welcome! Please read our contributing guidelines before submitting PRs.

## License

MIT License - see LICENSE file for details.

## Disclaimer

This project is for educational purposes. It is not affiliated with DoorDash, Uber Eats, Grubhub, or Seamless. Always verify prices on official platforms before ordering.
