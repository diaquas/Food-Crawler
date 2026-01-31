import { useState } from 'react'
import { Search, Loader2 } from 'lucide-react'

function SearchBar({ value, onChange, onSearch, loading }) {
  const handleSubmit = (e) => {
    e.preventDefault()
    onSearch(value)
  }

  const handleQuickSearch = (term) => {
    onChange(term)
    onSearch(term)
  }

  const quickSearches = [
    { label: 'Pizza', icon: '🍕' },
    { label: 'Burgers', icon: '🍔' },
    { label: 'Sushi', icon: '🍣' },
    { label: 'Chinese', icon: '🥡' },
    { label: 'Mexican', icon: '🌮' },
    { label: 'Thai', icon: '🍜' },
  ]

  return (
    <div>
      <form onSubmit={handleSubmit} className="relative">
        <div className="relative">
          <Search className="absolute left-4 top-1/2 -translate-y-1/2 h-5 w-5 text-gray-400" />
          <input
            type="text"
            value={value}
            onChange={(e) => onChange(e.target.value)}
            placeholder="Search restaurants or cuisines..."
            className="input pl-12 pr-24"
          />
          <button
            type="submit"
            disabled={loading}
            className="absolute right-2 top-1/2 -translate-y-1/2 btn-primary py-2"
          >
            {loading ? (
              <Loader2 className="h-5 w-5 animate-spin" />
            ) : (
              'Search'
            )}
          </button>
        </div>
      </form>

      {/* Quick search tags */}
      <div className="mt-3 flex flex-wrap gap-2">
        <span className="text-sm text-gray-500">Quick search:</span>
        {quickSearches.map((item) => (
          <button
            key={item.label}
            onClick={() => handleQuickSearch(item.label)}
            className="inline-flex items-center gap-1 px-3 py-1 bg-white border border-gray-200 rounded-full text-sm hover:bg-gray-50 hover:border-gray-300 transition-colors"
          >
            <span>{item.icon}</span>
            <span>{item.label}</span>
          </button>
        ))}
      </div>
    </div>
  )
}

export default SearchBar
