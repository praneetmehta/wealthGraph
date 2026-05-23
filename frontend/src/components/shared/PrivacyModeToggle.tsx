import { Eye, EyeOff } from 'lucide-react';
import usePrivacyModeStore from '@store/usePrivacyModeStore';

export function PrivacyModeToggle({
  className = '',
  size = 'sm',
  variant = 'ghost',
}: {
  className?: string;
  size?: 'sm' | 'md';
  /** `pill` matches mobile header theme/moon buttons */
  variant?: 'ghost' | 'pill';
}) {
  const privacyMode = usePrivacyModeStore((s) => s.privacyMode);
  const togglePrivacyMode = usePrivacyModeStore((s) => s.togglePrivacyMode);
  const iconClass = size === 'sm' ? 'w-4 h-4' : 'w-5 h-5';
  const Icon = privacyMode ? EyeOff : Eye;

  const pillClass = variant === 'pill'
    ? 'p-2 rounded-full border transition-all'
    : `rounded-lg transition-colors hover:bg-white/5 ${size === 'sm' ? 'p-1.5' : 'p-2'}`;

  return (
    <button
      type="button"
      onClick={togglePrivacyMode}
      className={`${pillClass} ${className}`}
      style={variant === 'pill' ? {
        backgroundColor: privacyMode ? 'var(--chip-pos-bg)' : 'var(--pill-bg)',
        borderColor: privacyMode ? 'var(--chip-pos-border)' : 'var(--pill-border)',
        color: privacyMode ? 'var(--chip-pos-text)' : 'var(--nav-inactive-icon)',
      } : {
        color: privacyMode ? 'var(--color-gain)' : 'var(--text-dimmed)',
      }}
      aria-pressed={privacyMode}
      aria-label={privacyMode ? 'Show financial amounts' : 'Hide financial amounts (privacy mode)'}
      title={privacyMode ? 'Show amounts' : 'Hide amounts (privacy mode)'}
    >
      <Icon className={iconClass} aria-hidden />
    </button>
  );
}

export default PrivacyModeToggle;
