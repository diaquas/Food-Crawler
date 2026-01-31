import { Check } from 'lucide-react'

const PLATFORMS = [
  { id: 'doordash', name: 'DoorDash', color: 'bg-red-500' },
  { id: 'uber_eats', name: 'Uber Eats', color: 'bg-green-500' },
  { id: 'grubhub', name: 'Grubhub', color: 'bg-rose-500' },
  { id: 'seamless', name: 'Seamless', color: 'bg-orange-500' },
]

function PlatformFilter({ selected, onChange }) {
  const togglePlatform = (platformId) => {
    if (selected.includes(platformId)) {
      onChange(selected.filter((id) => id !== platformId))
    } else {
      onChange([...selected, platformId])
    }
  }

  const selectAll = () => {
    onChange([])
  }

  return (
    <div className="flex flex-wrap items-center gap-2">
      <span className="text-sm text-gray-600">Platforms:</span>

      <button
        onClick={selectAll}
        className={`px-3 py-1.5 text-sm rounded-full border transition-colors ${
          selected.length === 0
            ? 'bg-blue-600 text-white border-blue-600'
            : 'bg-white text-gray-700 border-gray-300 hover:border-gray-400'
        }`}
      >
        All
      </button>

      {PLATFORMS.map((platform) => {
        const isSelected = selected.includes(platform.id)
        return (
          <button
            key={platform.id}
            onClick={() => togglePlatform(platform.id)}
            className={`inline-flex items-center gap-1.5 px-3 py-1.5 text-sm rounded-full border transition-colors ${
              isSelected
                ? 'bg-gray-900 text-white border-gray-900'
                : 'bg-white text-gray-700 border-gray-300 hover:border-gray-400'
            }`}
          >
            <span className={`w-2 h-2 rounded-full ${platform.color}`} />
            {platform.name}
            {isSelected && <Check className="w-3 h-3" />}
          </button>
        )
      })}
    </div>
  )
}

export default PlatformFilter
