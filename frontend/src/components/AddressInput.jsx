import { useState, useRef, useEffect } from 'react'
import { MapPin, X, Navigation, Loader2 } from 'lucide-react'

function AddressInput({ value, onChange }) {
  const [inputValue, setInputValue] = useState('')
  const [suggestions, setSuggestions] = useState([])
  const [showSuggestions, setShowSuggestions] = useState(false)
  const [isLocating, setIsLocating] = useState(false)
  const inputRef = useRef(null)
  const suggestionsRef = useRef(null)

  // Close suggestions when clicking outside
  useEffect(() => {
    function handleClickOutside(event) {
      if (
        suggestionsRef.current &&
        !suggestionsRef.current.contains(event.target) &&
        !inputRef.current.contains(event.target)
      ) {
        setShowSuggestions(false)
      }
    }

    document.addEventListener('mousedown', handleClickOutside)
    return () => document.removeEventListener('mousedown', handleClickOutside)
  }, [])

  // Debounced address lookup
  useEffect(() => {
    if (inputValue.length < 3) {
      setSuggestions([])
      return
    }

    const timer = setTimeout(() => {
      // Mock suggestions - in production, use Google Places API or similar
      const mockSuggestions = [
        {
          address: inputValue,
          city: 'New York',
          state: 'NY',
          zipCode: '10001',
          formatted: `${inputValue}, New York, NY 10001`,
          latitude: 40.7484,
          longitude: -73.9967,
        },
        {
          address: inputValue,
          city: 'Brooklyn',
          state: 'NY',
          zipCode: '11201',
          formatted: `${inputValue}, Brooklyn, NY 11201`,
          latitude: 40.6892,
          longitude: -73.9892,
        },
        {
          address: inputValue,
          city: 'Manhattan',
          state: 'NY',
          zipCode: '10016',
          formatted: `${inputValue}, Manhattan, NY 10016`,
          latitude: 40.7459,
          longitude: -73.9777,
        },
      ]
      setSuggestions(mockSuggestions)
      setShowSuggestions(true)
    }, 300)

    return () => clearTimeout(timer)
  }, [inputValue])

  // Handle suggestion selection
  const handleSelectSuggestion = (suggestion) => {
    setInputValue(suggestion.formatted)
    setSuggestions([])
    setShowSuggestions(false)
    onChange(suggestion)
  }

  // Handle current location
  const handleUseCurrentLocation = () => {
    if (!navigator.geolocation) {
      alert('Geolocation is not supported by your browser')
      return
    }

    setIsLocating(true)

    navigator.geolocation.getCurrentPosition(
      async (position) => {
        const { latitude, longitude } = position.coords

        // Mock reverse geocoding - in production use a real geocoding service
        const mockAddress = {
          address: '123 Current Location St',
          city: 'New York',
          state: 'NY',
          zipCode: '10001',
          formatted: '123 Current Location St, New York, NY 10001',
          latitude,
          longitude,
        }

        setInputValue(mockAddress.formatted)
        onChange(mockAddress)
        setIsLocating(false)
      },
      (error) => {
        console.error('Geolocation error:', error)
        alert('Unable to get your location. Please enter your address manually.')
        setIsLocating(false)
      },
      { enableHighAccuracy: true, timeout: 10000 }
    )
  }

  // Clear address
  const handleClear = () => {
    setInputValue('')
    setSuggestions([])
    onChange(null)
    inputRef.current?.focus()
  }

  return (
    <div className="card p-4 sm:p-6">
      <div className="flex items-center gap-2 mb-3">
        <MapPin className="h-5 w-5 text-blue-600" />
        <h2 className="text-lg font-semibold text-gray-900">Delivery Address</h2>
      </div>

      <p className="text-sm text-gray-600 mb-4">
        Enter your address to find restaurants that deliver to you
      </p>

      <div className="relative">
        <div className="flex gap-2">
          <div className="relative flex-1">
            <input
              ref={inputRef}
              type="text"
              value={inputValue}
              onChange={(e) => setInputValue(e.target.value)}
              onFocus={() => suggestions.length > 0 && setShowSuggestions(true)}
              placeholder="Enter your street address..."
              className="input pr-10"
              autoComplete="off"
            />

            {inputValue && (
              <button
                onClick={handleClear}
                className="absolute right-3 top-1/2 -translate-y-1/2 text-gray-400 hover:text-gray-600"
              >
                <X className="h-5 w-5" />
              </button>
            )}
          </div>

          <button
            onClick={handleUseCurrentLocation}
            disabled={isLocating}
            className="btn-secondary whitespace-nowrap"
            title="Use current location"
          >
            {isLocating ? (
              <Loader2 className="h-5 w-5 animate-spin" />
            ) : (
              <>
                <Navigation className="h-5 w-5 sm:mr-2" />
                <span className="hidden sm:inline">Use My Location</span>
              </>
            )}
          </button>
        </div>

        {/* Suggestions dropdown */}
        {showSuggestions && suggestions.length > 0 && (
          <div
            ref={suggestionsRef}
            className="absolute z-50 w-full mt-1 bg-white border border-gray-200 rounded-lg shadow-lg max-h-60 overflow-auto"
          >
            {suggestions.map((suggestion, index) => (
              <button
                key={index}
                onClick={() => handleSelectSuggestion(suggestion)}
                className="w-full px-4 py-3 text-left hover:bg-gray-50 flex items-start gap-3 border-b border-gray-100 last:border-0"
              >
                <MapPin className="h-5 w-5 text-gray-400 mt-0.5 flex-shrink-0" />
                <div>
                  <div className="font-medium text-gray-900">
                    {suggestion.address}
                  </div>
                  <div className="text-sm text-gray-500">
                    {suggestion.city}, {suggestion.state} {suggestion.zipCode}
                  </div>
                </div>
              </button>
            ))}
          </div>
        )}
      </div>

      {/* Selected address display */}
      {value && (
        <div className="mt-4 p-3 bg-blue-50 border border-blue-200 rounded-lg flex items-center gap-2">
          <MapPin className="h-5 w-5 text-blue-600 flex-shrink-0" />
          <span className="text-blue-900 font-medium flex-1">{value.formatted}</span>
          <button
            onClick={handleClear}
            className="text-blue-600 hover:text-blue-800"
          >
            Change
          </button>
        </div>
      )}
    </div>
  )
}

export default AddressInput
