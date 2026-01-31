import { useState, useCallback } from 'react'
import Header from './components/Header'
import AddressInput from './components/AddressInput'
import SearchBar from './components/SearchBar'
import RestaurantList from './components/RestaurantList'
import ComparisonModal from './components/ComparisonModal'
import PlatformFilter from './components/PlatformFilter'
import { searchRestaurants } from './services/api'

function App() {
  // User's delivery address
  const [address, setAddress] = useState(null)

  // Search state
  const [searchQuery, setSearchQuery] = useState('')
  const [selectedPlatforms, setSelectedPlatforms] = useState([])
  const [sortBy, setSortBy] = useState('best_match')
  const [useScraper, setUseScraper] = useState(false) // Toggle for real data

  // Results state
  const [results, setResults] = useState(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState(null)

  // Comparison modal
  const [selectedRestaurant, setSelectedRestaurant] = useState(null)

  // Handle address selection
  const handleAddressSelect = useCallback((newAddress) => {
    setAddress(newAddress)
    setResults(null)
    setError(null)
  }, [])

  // Handle search
  const handleSearch = useCallback(async (query = searchQuery) => {
    if (!address) {
      setError('Please enter your delivery address first')
      return
    }

    setLoading(true)
    setError(null)
    setSearchQuery(query)

    try {
      const searchParams = {
        address: address.address,
        city: address.city,
        state: address.state,
        zip_code: address.zipCode,
        latitude: address.latitude,
        longitude: address.longitude,
        query: query || undefined,
        platforms: selectedPlatforms.length > 0 ? selectedPlatforms : undefined,
        sort_by: sortBy,
        use_scraper: useScraper, // Use real scraping when enabled
      }

      const data = await searchRestaurants(searchParams)
      setResults(data)
    } catch (err) {
      setError(err.message || 'Failed to search restaurants')
      setResults(null)
    } finally {
      setLoading(false)
    }
  }, [address, searchQuery, selectedPlatforms, sortBy, useScraper])

  // Handle platform filter change
  const handlePlatformChange = useCallback((platforms) => {
    setSelectedPlatforms(platforms)
  }, [])

  // Handle sort change
  const handleSortChange = useCallback((newSort) => {
    setSortBy(newSort)
  }, [])

  // Open comparison modal
  const handleCompare = useCallback((restaurant) => {
    setSelectedRestaurant(restaurant)
  }, [])

  // Close comparison modal
  const handleCloseComparison = useCallback(() => {
    setSelectedRestaurant(null)
  }, [])

  return (
    <div className="min-h-screen bg-gray-50">
      <Header />

      <main className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-6">
        {/* Address Input Section */}
        <section className="mb-6">
          <AddressInput
            value={address}
            onChange={handleAddressSelect}
          />
        </section>

        {/* Search Section - Only show after address is set */}
        {address && (
          <section className="mb-6 animate-slide-up">
            <div className="flex flex-col gap-4">
              <SearchBar
                value={searchQuery}
                onChange={setSearchQuery}
                onSearch={handleSearch}
                loading={loading}
              />

              <div className="flex flex-col sm:flex-row gap-4 items-start sm:items-center justify-between">
                <PlatformFilter
                  selected={selectedPlatforms}
                  onChange={handlePlatformChange}
                />

                <div className="flex items-center gap-4">
                  {/* Real Data Toggle */}
                  <label className="flex items-center gap-2 cursor-pointer">
                    <input
                      type="checkbox"
                      checked={useScraper}
                      onChange={(e) => setUseScraper(e.target.checked)}
                      className="w-4 h-4 text-blue-600 rounded focus:ring-blue-500"
                    />
                    <span className="text-sm text-gray-600">
                      Use Real Data
                      <span className="text-xs text-gray-400 ml-1">(slower)</span>
                    </span>
                  </label>

                  <div className="flex items-center gap-2">
                    <label htmlFor="sort" className="text-sm text-gray-600">
                      Sort by:
                    </label>
                    <select
                      id="sort"
                      value={sortBy}
                      onChange={(e) => handleSortChange(e.target.value)}
                      className="input py-2 px-3 text-sm w-auto"
                    >
                      <option value="best_match">Best Match</option>
                      <option value="price">Lowest Price</option>
                      <option value="delivery_time">Fastest Delivery</option>
                      <option value="rating">Highest Rated</option>
                    </select>
                  </div>
                </div>
              </div>
            </div>
          </section>
        )}

        {/* Error Message */}
        {error && (
          <div className="mb-6 p-4 bg-red-50 border border-red-200 rounded-lg text-red-700">
            {error}
          </div>
        )}

        {/* Results Section */}
        {results && (
          <section className="animate-slide-up">
            <RestaurantList
              matchedRestaurants={results.matched_restaurants}
              unmatchedRestaurants={results.unmatched_restaurants}
              onCompare={handleCompare}
              loading={loading}
            />
          </section>
        )}

        {/* Empty State */}
        {!results && !loading && address && (
          <div className="text-center py-12">
            <div className="text-gray-400 mb-4">
              <svg
                className="mx-auto h-16 w-16"
                fill="none"
                viewBox="0 0 24 24"
                stroke="currentColor"
              >
                <path
                  strokeLinecap="round"
                  strokeLinejoin="round"
                  strokeWidth={1.5}
                  d="M21 21l-6-6m2-5a7 7 0 11-14 0 7 7 0 0114 0z"
                />
              </svg>
            </div>
            <h3 className="text-lg font-medium text-gray-900 mb-2">
              Search for restaurants
            </h3>
            <p className="text-gray-600">
              Enter a restaurant name or cuisine type to compare prices across platforms
            </p>
          </div>
        )}

        {/* Loading State */}
        {loading && !results && (
          <div className="text-center py-12">
            <div className="animate-spin rounded-full h-12 w-12 border-b-2 border-blue-600 mx-auto mb-4"></div>
            <p className="text-gray-600">
              {useScraper
                ? 'Scraping real data from delivery apps... This may take 30-60 seconds.'
                : 'Searching across all platforms...'}
            </p>
            {useScraper && (
              <p className="text-sm text-gray-400 mt-2">
                Launching browsers for DoorDash, Uber Eats, Grubhub, and Seamless
              </p>
            )}
          </div>
        )}
      </main>

      {/* Comparison Modal */}
      {selectedRestaurant && (
        <ComparisonModal
          restaurant={selectedRestaurant}
          onClose={handleCloseComparison}
        />
      )}
    </div>
  )
}

export default App
