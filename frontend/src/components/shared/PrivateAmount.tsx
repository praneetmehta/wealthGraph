import type { CSSProperties, ReactNode } from 'react';
import usePrivacyModeStore from '@store/usePrivacyModeStore';
import { PRIVACY_MASK } from '@/utils/privacyDisplay';

type PrivateAmountProps = {
  value: number | string | null | undefined;
  format?: (value: number) => string;
  className?: string;
  style?: CSSProperties;
  fallback?: ReactNode;
};

/** Inline numeric text that respects privacy mode (percentages use FlowPercent instead). */
export function PrivateAmount({
  value,
  format,
  className,
  style,
  fallback = '—',
}: PrivateAmountProps) {
  const privacyMode = usePrivacyModeStore((s) => s.privacyMode);

  if (value == null || value === '') {
    return <span className={className} style={style}>{fallback}</span>;
  }

  if (privacyMode) {
    return (
      <span className={className} style={style} aria-label="Value hidden">
        {PRIVACY_MASK}
      </span>
    );
  }

  const numeric = typeof value === 'number' ? value : Number(value);
  const text = format && Number.isFinite(numeric) ? format(numeric) : String(value);
  return <span className={className} style={style}>{text}</span>;
}

export default PrivateAmount;
