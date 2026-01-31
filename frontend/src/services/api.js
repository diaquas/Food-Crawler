import axios from 'axios'

// API base URL - in development, Vite proxy handles /api routes
const API_BASE = '/api/v1'

// Create axios instance with default config
const api = axios.create({
  baseURL: API_BASE,
  timeout: 120000, // 2 minutes for scraper requests
  headers: {
    'Content-Type': 'application/json',
  },
})

// Response interceptor for error handling
api.interceptors.response.use(
  (response) => response.data,
  (error) => {
    const message =
      error.response?.data?.detail ||
      error.response?.data?.message ||
      error.message ||
      'An error occurred'

    console.error('API Error:', message)
    return Promise.reject(new Error(message))
  }
)

/**
 * Search for restaurants across all platforms
 * @param {Object} params - Search parameters
 * @param {string} params.address - Street address
 * @param {string} params.city - City
 * @param {string} params.state - State
 * @param {string} params.zip_code - ZIP code
 * @param {number} [params.latitude] - Latitude
 * @param {number} [params.longitude] - Longitude
 * @param {string} [params.query] - Search query
 * @param {string[]} [params.platforms] - Platforms to search
 * @param {string} [params.sort_by] - Sort order
 * @param {boolean} [params.use_scraper] - Use real scraper (slower but real data)
 * @returns {Promise<Object>} Search results
 */
export async function searchRestaurants(params) {
  const { use_scraper, ...searchParams } = params

  // If using scraper, call the scraper endpoint
  if (use_scraper) {
    return scrapeRestaurants(searchParams)
  }

  // Otherwise use the standard search (mock data for now)
  try {
    const response = await api.post('/search', searchParams)
    return response
  } catch (error) {
    console.warn('Backend not available, using mock data')
    return getMockSearchResults(searchParams)
  }
}

/**
 * Scrape restaurants from delivery platforms (real data)
 * @param {Object} params - Search parameters
 * @returns {Promise<Object>} Scraped results
 */
export async function scrapeRestaurants(params) {
  try {
    console.log('Starting real scrape...', params)
    const response = await api.post('/scrape/search', {
      address: params.address,
      city: params.city,
      state: params.state,
      zip_code: params.zip_code,
      query: params.query,
      platforms: params.platforms || [],
      headless: true,
    })

    // Transform scraper response to match expected format
    return {
      query: params,
      matched_restaurants: response.matched_restaurants,
      unmatched_restaurants: response.unmatched_restaurants,
      total_restaurants: response.total_restaurants,
      platforms_searched: response.platforms_searched,
      platforms_succeeded: response.platforms_succeeded,
      search_time_ms: response.search_time_ms,
    }
  } catch (error) {
    console.error('Scraper failed:', error)
    throw error
  }
}

/**
 * Check scraper status
 * @returns {Promise<Object>} Scraper status
 */
export async function getScraperStatus() {
  try {
    const response = await api.get('/scrape/status')
    return response
  } catch (error) {
    return { status: 'unavailable', error: error.message }
  }
}

/**
 * Compare prices for a specific restaurant
 * @param {string} restaurantName - Restaurant name
 * @param {Object} location - Location details
 * @returns {Promise<Object>} Comparison results
 */
export async function compareRestaurant(restaurantName, location) {
  try {
    const response = await api.post('/compare', {
      restaurant_name: restaurantName,
      location,
    })
    return response
  } catch (error) {
    console.warn('Backend not available, using mock data')
    return getMockComparisonResult(restaurantName)
  }
}

/**
 * Get list of supported platforms
 * @returns {Promise<string[]>} Platform list
 */
export async function getPlatforms() {
  try {
    const response = await api.get('/platforms')
    return response
  } catch (error) {
    return ['doordash', 'uber_eats', 'grubhub', 'seamless']
  }
}

// Mock data for development/demo
function getMockSearchResults(params) {
  const mockMatched = [
    {
      canonical_name: "Joe's Pizza",
      canonical_address: '123 Main St, New York, NY',
      cuisine_types: ['Pizza', 'Italian'],
      match_confidence: 0.92,
      platform_count: 4,
      platforms: {
        doordash: {
          id: 'dd_1',
          platform: 'doordash',
          name: "Joe's Pizza",
          platform_url: 'https://doordash.com/store/joes-pizza',
          delivery_fee: 2.99,
          delivery_time_min: 25,
          delivery_time_max: 35,
          rating: 4.5,
          review_count: 1250,
          minimum_order: 12,
          is_open: true,
          promotions: ['$5 off $25+'],
        },
        uber_eats: {
          id: 'ue_1',
          platform: 'uber_eats',
          name: "Joe's Pizza NYC",
          platform_url: 'https://ubereats.com/store/joes-pizza',
          delivery_fee: 2.49,
          delivery_time_min: 20,
          delivery_time_max: 30,
          rating: 4.6,
          review_count: 2100,
          minimum_order: 10,
          is_open: true,
        },
        grubhub: {
          id: 'gh_1',
          platform: 'grubhub',
          name: "Joe's Pizza",
          platform_url: 'https://grubhub.com/restaurant/joes-pizza',
          delivery_fee: 0.99,
          delivery_time_min: 30,
          delivery_time_max: 45,
          rating: 4.4,
          review_count: 1875,
          minimum_order: 15,
          is_open: true,
          promotions: ['Free delivery on $20+'],
        },
        seamless: {
          id: 'sl_1',
          platform: 'seamless',
          name: "Joe's Pizza",
          platform_url: 'https://seamless.com/menu/joes-pizza',
          delivery_fee: 0,
          has_free_delivery: true,
          delivery_time_min: 25,
          delivery_time_max: 40,
          rating: 4.5,
          review_count: 2250,
          minimum_order: 10,
          is_open: true,
        },
      },
      best_price_platform: 'seamless',
      best_delivery_time_platform: 'uber_eats',
      best_rating_platform: 'uber_eats',
    },
    {
      canonical_name: 'Burger Palace',
      canonical_address: '456 Oak Ave, New York, NY',
      cuisine_types: ['Burgers', 'American', 'Fast Food'],
      match_confidence: 0.88,
      platform_count: 3,
      platforms: {
        doordash: {
          id: 'dd_2',
          platform: 'doordash',
          name: 'Burger Palace',
          platform_url: 'https://doordash.com/store/burger-palace',
          delivery_fee: 3.99,
          delivery_time_min: 20,
          delivery_time_max: 35,
          rating: 4.3,
          review_count: 890,
          minimum_order: 15,
          is_open: true,
        },
        uber_eats: {
          id: 'ue_2',
          platform: 'uber_eats',
          name: 'Burger Palace',
          platform_url: 'https://ubereats.com/store/burger-palace',
          delivery_fee: 3.99,
          delivery_time_min: 25,
          delivery_time_max: 40,
          rating: 4.4,
          review_count: 1560,
          minimum_order: 15,
          is_open: true,
        },
        grubhub: {
          id: 'gh_2',
          platform: 'grubhub',
          name: 'The Burger Palace',
          platform_url: 'https://grubhub.com/restaurant/burger-palace',
          delivery_fee: 1.99,
          delivery_time_min: 25,
          delivery_time_max: 40,
          rating: 4.2,
          review_count: 650,
          minimum_order: 12,
          is_open: true,
          promotions: ['20% off first order'],
        },
      },
      best_price_platform: 'grubhub',
      best_delivery_time_platform: 'doordash',
      best_rating_platform: 'uber_eats',
    },
    {
      canonical_name: 'Sushi Zen',
      canonical_address: '789 Pine Rd, New York, NY',
      cuisine_types: ['Sushi', 'Japanese', 'Asian'],
      match_confidence: 0.95,
      platform_count: 2,
      platforms: {
        uber_eats: {
          id: 'ue_3',
          platform: 'uber_eats',
          name: 'Sushi Zen',
          platform_url: 'https://ubereats.com/store/sushi-zen',
          delivery_fee: 0,
          has_free_delivery: true,
          delivery_time_min: 30,
          delivery_time_max: 45,
          rating: 4.8,
          review_count: 890,
          minimum_order: 20,
          is_open: true,
        },
        doordash: {
          id: 'dd_3',
          platform: 'doordash',
          name: 'Sushi Zen Japanese',
          platform_url: 'https://doordash.com/store/sushi-zen',
          delivery_fee: 4.99,
          delivery_time_min: 35,
          delivery_time_max: 50,
          rating: 4.7,
          review_count: 560,
          minimum_order: 25,
          is_open: true,
        },
      },
      best_price_platform: 'uber_eats',
      best_delivery_time_platform: 'uber_eats',
      best_rating_platform: 'uber_eats',
    },
  ]

  const mockUnmatched = [
    {
      id: 'dd_solo_1',
      platform: 'doordash',
      name: 'Taco Town Express',
      platform_url: 'https://doordash.com/store/taco-town',
      cuisine_types: ['Mexican', 'Tacos'],
      delivery_fee: 1.99,
      delivery_time_min: 15,
      delivery_time_max: 25,
      rating: 4.1,
      review_count: 320,
      is_open: true,
    },
    {
      id: 'gh_solo_1',
      platform: 'grubhub',
      name: 'Pho House',
      platform_url: 'https://grubhub.com/restaurant/pho-house',
      cuisine_types: ['Vietnamese', 'Pho', 'Asian'],
      delivery_fee: 2.49,
      delivery_time_min: 25,
      delivery_time_max: 40,
      rating: 4.6,
      review_count: 430,
      is_open: true,
    },
  ]

  // Filter by query if provided
  let filtered = mockMatched
  if (params.query) {
    const query = params.query.toLowerCase()
    filtered = mockMatched.filter(
      (r) =>
        r.canonical_name.toLowerCase().includes(query) ||
        r.cuisine_types.some((c) => c.toLowerCase().includes(query))
    )
  }

  return {
    query: params,
    matched_restaurants: filtered,
    unmatched_restaurants: mockUnmatched,
    total_restaurants: filtered.length + mockUnmatched.length,
    platforms_searched: 4,
    platforms_succeeded: 4,
    search_time_ms: 1250,
  }
}

function getMockComparisonResult(restaurantName) {
  return {
    restaurant_name: restaurantName,
    platforms: {
      doordash: { delivery_fee: 2.99, service_fee_percent: 15 },
      uber_eats: { delivery_fee: 2.49, service_fee_percent: 15 },
      grubhub: { delivery_fee: 0.99, service_fee_percent: 10 },
      seamless: { delivery_fee: 0, service_fee_percent: 6 },
    },
  }
}
