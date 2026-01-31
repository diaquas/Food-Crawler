import { useEffect } from 'react'
import {
  X,
  Star,
  Clock,
  Bike,
  DollarSign,
  TrendingDown,
  ExternalLink,
  CheckCircle,
  Award,
} from 'lucide-react'
import PlatformBadge from './PlatformBadge'

function ComparisonModal({ restaurant, onClose }) {
  const platforms = restaurant.platforms || {}
  const platformList = Object.entries(platforms)

  // Calculate best values
  const bestDeliveryFee = Math.min(
    ...platformList.map(([_, r]) => r.delivery_fee ?? Infinity)
  )
  const bestDeliveryTime = Math.min(
    ...platformList.map(([_, r]) => r.delivery_time_max ?? Infinity)
  )
  const bestRating = Math.max(
    ...platformList.map(([_, r]) => r.rating ?? 0)
  )

  // Find best overall platform
  const scores = platformList.map(([platform, data]) => {
    let score = 0
    if (data.delivery_fee === bestDeliveryFee) score += 3
    if (data.delivery_time_max === bestDeliveryTime) score += 2
    if (data.rating === bestRating) score += 1
    if (data.has_free_delivery) score += 2
    if (data.promotions?.length > 0) score += 1
    return { platform, data, score }
  })
  const bestOverall = scores.sort((a, b) => b.score - a.score)[0]

  // Lock body scroll when modal is open
  useEffect(() => {
    document.body.style.overflow = 'hidden'
    return () => {
      document.body.style.overflow = ''
    }
  }, [])

  // Close on escape key
  useEffect(() => {
    const handleEscape = (e) => {
      if (e.key === 'Escape') onClose()
    }
    window.addEventListener('keydown', handleEscape)
    return () => window.removeEventListener('keydown', handleEscape)
  }, [onClose])

  return (
    <div className="fixed inset-0 z-50 overflow-y-auto">
      {/* Backdrop */}
      <div
        className="fixed inset-0 bg-black/50 transition-opacity"
        onClick={onClose}
      />

      {/* Modal */}
      <div className="relative min-h-screen flex items-end sm:items-center justify-center p-0 sm:p-4">
        <div className="relative bg-white w-full sm:max-w-4xl sm:rounded-xl shadow-xl max-h-[90vh] overflow-hidden flex flex-col">
          {/* Header */}
          <div className="sticky top-0 bg-white border-b border-gray-200 px-4 sm:px-6 py-4 flex items-center justify-between z-10">
            <div>
              <h2 className="text-xl font-bold text-gray-900">
                {restaurant.canonical_name}
              </h2>
              <p className="text-sm text-gray-500">
                {restaurant.cuisine_types?.slice(0, 3).join(' • ')}
              </p>
            </div>
            <button
              onClick={onClose}
              className="p-2 text-gray-400 hover:text-gray-600 hover:bg-gray-100 rounded-lg"
            >
              <X className="w-6 h-6" />
            </button>
          </div>

          {/* Content */}
          <div className="overflow-y-auto flex-1 p-4 sm:p-6">
            {/* Best Deal Banner */}
            <div className="mb-6 p-4 bg-gradient-to-r from-green-50 to-emerald-50 border border-green-200 rounded-xl">
              <div className="flex items-center gap-3">
                <div className="p-2 bg-green-100 rounded-lg">
                  <Award className="w-6 h-6 text-green-600" />
                </div>
                <div>
                  <div className="font-semibold text-green-800">
                    Best Deal: Order on {bestOverall.data.platform?.replace('_', ' ') || bestOverall.platform.replace('_', ' ')}
                  </div>
                  <div className="text-sm text-green-700">
                    {bestOverall.data.delivery_fee === 0 || bestOverall.data.has_free_delivery
                      ? 'Free delivery'
                      : `$${bestOverall.data.delivery_fee?.toFixed(2)} delivery`}
                    {' • '}
                    {bestOverall.data.delivery_time_min}-{bestOverall.data.delivery_time_max} min
                    {bestOverall.data.promotions?.length > 0 && ' • Has promotions'}
                  </div>
                </div>
              </div>
            </div>

            {/* Side-by-side Comparison Table */}
            <div className="overflow-x-auto -mx-4 sm:mx-0">
              <table className="w-full min-w-[600px]">
                <thead>
                  <tr className="border-b border-gray-200">
                    <th className="text-left py-3 px-4 text-sm font-medium text-gray-500">
                      Platform
                    </th>
                    {platformList.map(([platform]) => (
                      <th key={platform} className="text-center py-3 px-4">
                        <PlatformBadge platform={platform} size="md" />
                      </th>
                    ))}
                  </tr>
                </thead>
                <tbody className="divide-y divide-gray-100">
                  {/* Delivery Fee Row */}
                  <tr className="hover:bg-gray-50">
                    <td className="py-4 px-4 text-sm font-medium text-gray-900 flex items-center gap-2">
                      <Bike className="w-4 h-4 text-gray-400" />
                      Delivery Fee
                    </td>
                    {platformList.map(([platform, data]) => {
                      const isBest = data.delivery_fee === bestDeliveryFee
                      return (
                        <td key={platform} className="py-4 px-4 text-center">
                          <div className={`inline-flex items-center gap-1 ${isBest ? 'text-green-600 font-semibold' : 'text-gray-700'}`}>
                            {data.delivery_fee === 0 || data.has_free_delivery
                              ? 'Free'
                              : `$${data.delivery_fee?.toFixed(2) ?? '?.??'}`}
                            {isBest && <CheckCircle className="w-4 h-4" />}
                          </div>
                        </td>
                      )
                    })}
                  </tr>

                  {/* Service Fee Row (estimated) */}
                  <tr className="hover:bg-gray-50">
                    <td className="py-4 px-4 text-sm font-medium text-gray-900 flex items-center gap-2">
                      <DollarSign className="w-4 h-4 text-gray-400" />
                      Service Fee
                      <span className="text-xs text-gray-400">(est.)</span>
                    </td>
                    {platformList.map(([platform]) => {
                      // Estimated service fees by platform
                      const serviceFees = {
                        doordash: '15%',
                        uber_eats: '15%',
                        grubhub: '10%',
                        seamless: '6%',
                      }
                      return (
                        <td key={platform} className="py-4 px-4 text-center text-gray-700">
                          {serviceFees[platform] || '~10%'}
                        </td>
                      )
                    })}
                  </tr>

                  {/* Delivery Time Row */}
                  <tr className="hover:bg-gray-50">
                    <td className="py-4 px-4 text-sm font-medium text-gray-900 flex items-center gap-2">
                      <Clock className="w-4 h-4 text-gray-400" />
                      Delivery Time
                    </td>
                    {platformList.map(([platform, data]) => {
                      const isBest = data.delivery_time_max === bestDeliveryTime
                      return (
                        <td key={platform} className="py-4 px-4 text-center">
                          <div className={`inline-flex items-center gap-1 ${isBest ? 'text-green-600 font-semibold' : 'text-gray-700'}`}>
                            {data.delivery_time_min && data.delivery_time_max
                              ? `${data.delivery_time_min}-${data.delivery_time_max} min`
                              : '?? min'}
                            {isBest && <CheckCircle className="w-4 h-4" />}
                          </div>
                        </td>
                      )
                    })}
                  </tr>

                  {/* Rating Row */}
                  <tr className="hover:bg-gray-50">
                    <td className="py-4 px-4 text-sm font-medium text-gray-900 flex items-center gap-2">
                      <Star className="w-4 h-4 text-gray-400" />
                      Rating
                    </td>
                    {platformList.map(([platform, data]) => {
                      const isBest = data.rating === bestRating
                      return (
                        <td key={platform} className="py-4 px-4 text-center">
                          <div className={`inline-flex items-center gap-1 ${isBest ? 'text-green-600 font-semibold' : 'text-gray-700'}`}>
                            <Star className="w-4 h-4 text-yellow-400 fill-yellow-400" />
                            {data.rating?.toFixed(1) ?? 'N/A'}
                            {data.review_count && (
                              <span className="text-xs text-gray-400">
                                ({data.review_count.toLocaleString()})
                              </span>
                            )}
                            {isBest && <CheckCircle className="w-4 h-4 text-green-600" />}
                          </div>
                        </td>
                      )
                    })}
                  </tr>

                  {/* Minimum Order Row */}
                  <tr className="hover:bg-gray-50">
                    <td className="py-4 px-4 text-sm font-medium text-gray-900 flex items-center gap-2">
                      <DollarSign className="w-4 h-4 text-gray-400" />
                      Minimum Order
                    </td>
                    {platformList.map(([platform, data]) => (
                      <td key={platform} className="py-4 px-4 text-center text-gray-700">
                        {data.minimum_order
                          ? `$${data.minimum_order.toFixed(2)}`
                          : 'None'}
                      </td>
                    ))}
                  </tr>

                  {/* Promotions Row */}
                  <tr className="hover:bg-gray-50">
                    <td className="py-4 px-4 text-sm font-medium text-gray-900 flex items-center gap-2">
                      <TrendingDown className="w-4 h-4 text-gray-400" />
                      Promotions
                    </td>
                    {platformList.map(([platform, data]) => (
                      <td key={platform} className="py-4 px-4 text-center">
                        {data.promotions?.length > 0 ? (
                          <div className="space-y-1">
                            {data.promotions.map((promo, i) => (
                              <div
                                key={i}
                                className="text-xs bg-orange-50 text-orange-700 px-2 py-1 rounded inline-block"
                              >
                                {promo}
                              </div>
                            ))}
                          </div>
                        ) : (
                          <span className="text-gray-400">—</span>
                        )}
                      </td>
                    ))}
                  </tr>
                </tbody>
              </table>
            </div>

            {/* Order Buttons */}
            <div className="mt-6 grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
              {platformList.map(([platform, data]) => {
                const isBest = platform === bestOverall.platform
                return (
                  <a
                    key={platform}
                    href={data.platform_url || '#'}
                    target="_blank"
                    rel="noopener noreferrer"
                    className={`flex items-center justify-center gap-2 px-4 py-3 rounded-lg font-medium transition-colors ${
                      isBest
                        ? 'bg-green-600 text-white hover:bg-green-700'
                        : 'bg-gray-100 text-gray-700 hover:bg-gray-200'
                    }`}
                  >
                    <PlatformBadge platform={platform} size="sm" showDot={false} />
                    {isBest && <span className="text-xs">(Best)</span>}
                    <ExternalLink className="w-4 h-4" />
                  </a>
                )
              })}
            </div>
          </div>
        </div>
      </div>
    </div>
  )
}

export default ComparisonModal
