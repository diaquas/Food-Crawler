import { Utensils } from 'lucide-react'

function Header() {
  return (
    <header className="bg-white border-b border-gray-200 sticky top-0 z-40">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
        <div className="flex items-center justify-between h-16">
          {/* Logo */}
          <div className="flex items-center gap-2">
            <div className="bg-blue-600 p-2 rounded-lg">
              <Utensils className="h-6 w-6 text-white" />
            </div>
            <div>
              <h1 className="text-xl font-bold text-gray-900">FoodCompare</h1>
              <p className="text-xs text-gray-500 hidden sm:block">
                Find the best delivery deals
              </p>
            </div>
          </div>

          {/* Platform logos */}
          <div className="hidden md:flex items-center gap-4">
            <span className="text-xs text-gray-400">Comparing:</span>
            <div className="flex items-center gap-3">
              <span className="platform-badge-doordash">DoorDash</span>
              <span className="platform-badge-ubereats">Uber Eats</span>
              <span className="platform-badge-grubhub">Grubhub</span>
              <span className="platform-badge-seamless">Seamless</span>
            </div>
          </div>
        </div>
      </div>
    </header>
  )
}

export default Header
