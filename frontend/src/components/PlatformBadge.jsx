const PLATFORM_CONFIG = {
  doordash: {
    name: 'DoorDash',
    bgColor: 'bg-red-100',
    textColor: 'text-red-700',
    dotColor: 'bg-red-500',
  },
  uber_eats: {
    name: 'Uber Eats',
    bgColor: 'bg-green-100',
    textColor: 'text-green-700',
    dotColor: 'bg-green-500',
  },
  grubhub: {
    name: 'Grubhub',
    bgColor: 'bg-rose-100',
    textColor: 'text-rose-700',
    dotColor: 'bg-rose-500',
  },
  seamless: {
    name: 'Seamless',
    bgColor: 'bg-orange-100',
    textColor: 'text-orange-700',
    dotColor: 'bg-orange-500',
  },
}

function PlatformBadge({ platform, size = 'md', showDot = true }) {
  const config = PLATFORM_CONFIG[platform] || {
    name: platform,
    bgColor: 'bg-gray-100',
    textColor: 'text-gray-700',
    dotColor: 'bg-gray-500',
  }

  const sizeClasses = {
    sm: 'px-2 py-0.5 text-xs',
    md: 'px-2.5 py-1 text-sm',
    lg: 'px-3 py-1.5 text-base',
  }

  const dotSizes = {
    sm: 'w-1.5 h-1.5',
    md: 'w-2 h-2',
    lg: 'w-2.5 h-2.5',
  }

  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-full font-medium ${config.bgColor} ${config.textColor} ${sizeClasses[size]}`}
    >
      {showDot && (
        <span className={`rounded-full ${config.dotColor} ${dotSizes[size]}`} />
      )}
      {config.name}
    </span>
  )
}

export default PlatformBadge
