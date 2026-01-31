import { Star, Clock, DollarSign, ChevronRight, TrendingDown, Bike } from 'lucide-react'
import PlatformBadge from './PlatformBadge'

function RestaurantCard({ restaurant, isMatched, onCompare }) {
  // For matched restaurants, extract platform data
  const platforms = isMatched ? restaurant.platforms : { [restaurant.platform]: restaurant }
  const platformList = Object.entries(platforms)

  // Find best deal
  const bestDeliveryFee = Math.min(
    ...platformList.map(([_, r]) => r.delivery_fee ?? Infinity)
  )
  const bestDeliveryTime = Math.min(
    ...platformList.map(([_, r]) => r.delivery_time_max ?? Infinity)
  )
  const bestRating = Math.max(
    ...platformList.map(([_, r]) => r.rating ?? 0)
  )

  // Calculate potential savings
  const maxDeliveryFee = Math.max(
    ...platformList.map(([_, r]) => r.delivery_fee ?? 0)
  )
  const savings = maxDeliveryFee - bestDeliveryFee

  // Get display name and cuisine
  const name = isMatched ? restaurant.canonical_name : restaurant.name
  const cuisines = isMatched
    ? restaurant.cuisine_types
    : restaurant.cuisine_types || []

  return (
    <div className="card hover:shadow-md transition-shadow">
      {/* Header */}
      <div className="p-4 border-b border-gray-100">
        <div className="flex items-start justify-between gap-2">
          <div className="flex-1 min-w-0">
            <h3 className="font-semibold text-gray-900 truncate">{name}</h3>
            {cuisines.length > 0 && (
              <p className="text-sm text-gray-500 truncate">
                {cuisines.slice(0, 3).join(' • ')}
              </p>
            )}
          </div>

          {/* Multi-platform indicator */}
          {isMatched && platformList.length > 1 && (
            <div className="flex-shrink-0">
              <span className="inline-flex items-center px-2 py-1 bg-green-100 text-green-700 text-xs font-medium rounded-full">
                {platformList.length} apps
              </span>
            </div>
          )}
        </div>

        {/* Savings badge */}
        {savings > 0 && (
          <div className="mt-2 inline-flex items-center gap-1 px-2 py-1 bg-green-50 text-green-700 text-xs font-medium rounded">
            <TrendingDown className="w-3 h-3" />
            Save up to ${savings.toFixed(2)} on delivery
          </div>
        )}
      </div>

      {/* Platform Comparison */}
      <div className="p-4">
        <div className="space-y-3">
          {platformList.map(([platform, data]) => {
            const isBestFee = data.delivery_fee === bestDeliveryFee
            const isBestTime = data.delivery_time_max === bestDeliveryTime
            const isBestRating = data.rating === bestRating

            return (
              <div
                key={platform}
                className={`flex items-center gap-3 p-2 rounded-lg ${
                  isBestFee ? 'bg-green-50 ring-1 ring-green-200' : 'bg-gray-50'
                }`}
              >
                <PlatformBadge platform={platform} size="sm" />

                <div className="flex-1 flex items-center gap-4 text-sm">
                  {/* Delivery Fee */}
                  <div className="flex items-center gap-1" title="Delivery fee">
                    <Bike className="w-4 h-4 text-gray-400" />
                    <span className={isBestFee ? 'font-semibold text-green-700' : 'text-gray-600'}>
                      {data.delivery_fee === 0 || data.has_free_delivery
                        ? 'Free'
                        : `$${data.delivery_fee?.toFixed(2) ?? '?.??'}`}
                    </span>
                    {isBestFee && platformList.length > 1 && (
                      <span className="text-green-600 text-xs">Best</span>
                    )}
                  </div>

                  {/* Delivery Time */}
                  <div className="flex items-center gap-1" title="Delivery time">
                    <Clock className="w-4 h-4 text-gray-400" />
                    <span className={isBestTime ? 'font-medium' : 'text-gray-600'}>
                      {data.delivery_time_min && data.delivery_time_max
                        ? `${data.delivery_time_min}-${data.delivery_time_max}m`
                        : '?? min'}
                    </span>
                  </div>

                  {/* Rating */}
                  {data.rating && (
                    <div className="flex items-center gap-1" title="Rating">
                      <Star className="w-4 h-4 text-yellow-400 fill-yellow-400" />
                      <span className={isBestRating ? 'font-medium' : 'text-gray-600'}>
                        {data.rating.toFixed(1)}
                      </span>
                    </div>
                  )}
                </div>
              </div>
            )
          })}
        </div>

        {/* Promotions */}
        {platformList.some(([_, data]) => data.promotions?.length > 0) && (
          <div className="mt-3 space-y-1">
            {platformList.map(([platform, data]) =>
              data.promotions?.map((promo, i) => (
                <div
                  key={`${platform}-${i}`}
                  className="text-xs text-orange-600 bg-orange-50 px-2 py-1 rounded"
                >
                  {promo}
                </div>
              ))
            )}
          </div>
        )}
      </div>

      {/* Compare Button */}
      {isMatched && platformList.length > 1 && (
        <div className="px-4 pb-4">
          <button
            onClick={() => onCompare(restaurant)}
            className="w-full btn-primary flex items-center justify-center gap-2"
          >
            View Full Comparison
            <ChevronRight className="w-4 h-4" />
          </button>
        </div>
      )}

      {/* Single Platform Order Button */}
      {(!isMatched || platformList.length === 1) && (
        <div className="px-4 pb-4">
          <a
            href={platformList[0]?.[1]?.platform_url || '#'}
            target="_blank"
            rel="noopener noreferrer"
            className="w-full btn-secondary flex items-center justify-center gap-2"
          >
            Order on {platformList[0]?.[0]?.replace('_', ' ') || 'Platform'}
            <ChevronRight className="w-4 h-4" />
          </a>
        </div>
      )}
    </div>
  )
}

export default RestaurantCard
