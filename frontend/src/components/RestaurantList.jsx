import RestaurantCard from './RestaurantCard'
import { TrendingUp, Store } from 'lucide-react'

function RestaurantList({ matchedRestaurants, unmatchedRestaurants, onCompare, loading }) {
  const hasMatches = matchedRestaurants && matchedRestaurants.length > 0
  const hasUnmatched = unmatchedRestaurants && unmatchedRestaurants.length > 0

  if (!hasMatches && !hasUnmatched) {
    return (
      <div className="text-center py-12">
        <Store className="mx-auto h-16 w-16 text-gray-300 mb-4" />
        <h3 className="text-lg font-medium text-gray-900 mb-2">
          No restaurants found
        </h3>
        <p className="text-gray-600">
          Try a different search term or expand your delivery area
        </p>
      </div>
    )
  }

  return (
    <div className="space-y-8">
      {/* Matched Restaurants - Best Deals */}
      {hasMatches && (
        <section>
          <div className="flex items-center gap-2 mb-4">
            <TrendingUp className="h-5 w-5 text-green-600" />
            <h2 className="text-lg font-semibold text-gray-900">
              Compare & Save
            </h2>
            <span className="text-sm text-gray-500">
              ({matchedRestaurants.length} restaurants on multiple platforms)
            </span>
          </div>

          <p className="text-sm text-gray-600 mb-4">
            These restaurants are available on multiple delivery apps. Compare prices to find the best deal!
          </p>

          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
            {matchedRestaurants.map((match, index) => (
              <RestaurantCard
                key={match.canonical_name + index}
                restaurant={match}
                isMatched={true}
                onCompare={onCompare}
              />
            ))}
          </div>
        </section>
      )}

      {/* Unmatched Restaurants */}
      {hasUnmatched && (
        <section>
          <div className="flex items-center gap-2 mb-4">
            <Store className="h-5 w-5 text-gray-600" />
            <h2 className="text-lg font-semibold text-gray-900">
              Other Restaurants
            </h2>
            <span className="text-sm text-gray-500">
              ({unmatchedRestaurants.length} on single platform)
            </span>
          </div>

          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
            {unmatchedRestaurants.map((restaurant, index) => (
              <RestaurantCard
                key={restaurant.id + index}
                restaurant={restaurant}
                isMatched={false}
                onCompare={onCompare}
              />
            ))}
          </div>
        </section>
      )}
    </div>
  )
}

export default RestaurantList
