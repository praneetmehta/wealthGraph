import NumberFlow, { NumberFlowGroup, type Format } from '@number-flow/react';
import { useEffect, useRef, useState, type CSSProperties, type ReactNode } from 'react';
import usePrivacyModeStore from '@store/usePrivacyModeStore';
import { PRIVACY_MASK } from '@/utils/privacyDisplay';

const FLOW_STYLE: CSSProperties = {
  fontVariantNumeric: 'tabular-nums',
  lineHeight: 0.85,
};

const FLASH_MS = 650;

/** Default digit roll — faster than @number-flow/react's 900ms so live values can keep up. */
export const FLOW_DEFAULT_TIMINGS = {
  transformTiming: { duration: 320, easing: 'ease-out' },
  spinTiming: { duration: 320, easing: 'ease-out' },
  opacityTiming: { duration: 160, easing: 'ease-out' },
} as const;

/** Stat cards / playheads that tick many times per second (e.g. simulation replay). */
export const FLOW_TIMINGS_LIVE = {
  transformTiming: { duration: 160, easing: 'ease-out' },
  spinTiming: { duration: 160, easing: 'ease-out' },
  opacityTiming: { duration: 90, easing: 'ease-out' },
} as const;

/** Hero net worth — animate display value; flash only on real portfolio moves. */
export const FLOW_HERO = { animated: true, flash: true } as const;

/** Live replay counters — fast roll, no flash on every tick. */
export const FLOW_LIVE = { animated: true, flash: false, ...FLOW_TIMINGS_LIVE } as const;

/** Use on dense lists / secondary stats to skip digit spin and color flash. */
export const FLOW_STATIC = { animated: false, flash: false } as const;

type FlashDir = 'up' | 'down';

type FlowTimingProps = {
  transformTiming?: EffectTiming;
  spinTiming?: EffectTiming;
  opacityTiming?: EffectTiming;
};

type FlowBaseProps = FlowTimingProps & {
  value: number;
  className?: string;
  style?: CSSProperties;
  locales?: Intl.LocalesArgument;
  /** Brief green/red flash when the value ticks up or down. */
  flash?: boolean;
  /** Digit spin animation (disable in lists for performance). */
  animated?: boolean;
  /** When set, flash tracks this value instead of `value` (e.g. native total while display converts). */
  flashValue?: number;
  /** Resets flash baseline without triggering (e.g. display currency code). */
  flashResetKey?: string | number;
};

function sanitize(value: number): number {
  return Number.isFinite(value) ? value : 0;
}

function useValueFlash(
  trackedValue: number,
  enabled: boolean,
  resetKey?: string | number,
): FlashDir | null {
  const prev = useRef<number | null>(null);
  const prevKey = useRef<string | number | undefined>(resetKey);
  const wasEnabled = useRef(enabled);
  const [flash, setFlash] = useState<FlashDir | null>(null);

  useEffect(() => {
    if (!enabled) {
      wasEnabled.current = false;
      return;
    }

    const current = sanitize(trackedValue);

    if (!wasEnabled.current || (resetKey !== undefined && resetKey !== prevKey.current)) {
      prev.current = current;
      prevKey.current = resetKey;
      wasEnabled.current = true;
      setFlash(null);
      return;
    }

    if (prev.current !== null && current !== prev.current) {
      setFlash(current > prev.current ? 'up' : 'down');
    }
    prev.current = current;
    wasEnabled.current = true;
  }, [trackedValue, enabled, resetKey]);

  useEffect(() => {
    if (!flash) return;
    const timer = window.setTimeout(() => setFlash(null), FLASH_MS);
    return () => window.clearTimeout(timer);
  }, [flash]);

  return flash;
}

function PrivacyMaskedValue({
  className,
  style,
}: {
  className?: string;
  style?: CSSProperties;
}) {
  return (
    <span
      className={className}
      style={{ ...FLOW_STYLE, ...style }}
      aria-label="Value hidden"
    >
      {PRIVACY_MASK}
    </span>
  );
}

function isPercentDisplay(suffix?: string): boolean {
  return suffix === '%';
}

/** Generic animated number. */
export function FlowNumber({
  value,
  format,
  className,
  style,
  locales,
  prefix,
  suffix,
  flash = true,
  animated = true,
  flashValue,
  flashResetKey,
  transformTiming = FLOW_DEFAULT_TIMINGS.transformTiming,
  spinTiming = FLOW_DEFAULT_TIMINGS.spinTiming,
  opacityTiming = FLOW_DEFAULT_TIMINGS.opacityTiming,
}: FlowBaseProps & {
  format?: Format;
  prefix?: string;
  suffix?: string;
}) {
  const privacyMode = usePrivacyModeStore((s) => s.privacyMode);
  const flashDir = useValueFlash(flashValue ?? value, flash, flashResetKey);

  if (privacyMode && !isPercentDisplay(suffix)) {
    return <PrivacyMaskedValue className={className} style={style} />;
  }

  const mergedStyle: CSSProperties = {
    ...FLOW_STYLE,
    ...style,
    ...(flashDir ? { transition: 'color 0.55s ease' } : {}),
    ...(flashDir === 'up'
      ? { color: 'var(--color-gain)' }
      : flashDir === 'down'
        ? { color: 'var(--color-loss)' }
        : {}),
  };

  return (
    <NumberFlow
      value={sanitize(value)}
      format={format}
      prefix={prefix}
      suffix={suffix}
      locales={locales}
      className={className}
      style={mergedStyle}
      animated={animated}
      transformTiming={transformTiming}
      spinTiming={spinTiming}
      opacityTiming={opacityTiming}
      {...(animated ? { willChange: true } : {})}
    />
  );
}

/** Currency with optional fraction digits. */
export function FlowCurrency({
  value,
  currency = 'USD',
  maximumFractionDigits = 0,
  minimumFractionDigits,
  className,
  style,
  flash,
  animated,
  flashValue,
  flashResetKey,
  transformTiming,
  spinTiming,
  opacityTiming,
}: FlowBaseProps & {
  currency?: string;
  maximumFractionDigits?: number;
  minimumFractionDigits?: number;
}) {
  return (
    <FlowNumber
      value={value}
      className={className}
      style={style}
      flash={flash}
      animated={animated}
      flashValue={flashValue}
      flashResetKey={flashResetKey}
      transformTiming={transformTiming}
      spinTiming={spinTiming}
      opacityTiming={opacityTiming}
      format={{
        style: 'currency',
        currency,
        maximumFractionDigits,
        ...(minimumFractionDigits !== undefined ? { minimumFractionDigits } : {}),
      }}
    />
  );
}

/** Currency that shows + / − automatically. */
export function FlowSignedCurrency({
  value,
  currency = 'USD',
  maximumFractionDigits = 0,
  className,
  style,
  flash,
  animated,
  transformTiming,
  spinTiming,
  opacityTiming,
}: FlowBaseProps & {
  currency?: string;
  maximumFractionDigits?: number;
}) {
  return (
    <FlowNumber
      value={value}
      className={className}
      style={style}
      flash={flash}
      animated={animated}
      transformTiming={transformTiming}
      spinTiming={spinTiming}
      opacityTiming={opacityTiming}
      format={{
        style: 'currency',
        currency,
        maximumFractionDigits,
        signDisplay: 'exceptZero',
      }}
    />
  );
}

/** Percent with automatic sign. */
export function FlowPercent({
  value,
  maximumFractionDigits = 2,
  className,
  style,
  flash,
  animated,
  transformTiming,
  spinTiming,
  opacityTiming,
}: FlowBaseProps & { maximumFractionDigits?: number }) {
  return (
    <FlowNumber
      value={value}
      className={className}
      style={style}
      flash={flash}
      animated={animated}
      transformTiming={transformTiming}
      spinTiming={spinTiming}
      opacityTiming={opacityTiming}
      format={{ maximumFractionDigits, signDisplay: 'exceptZero' }}
      suffix="%"
    />
  );
}

/** Compact dollar display for chart axes and large totals ($728k, $1.2M). */
export function FlowCompactCurrency({
  value,
  currency = 'USD',
  className,
  style,
  flash,
  animated,
  transformTiming,
  spinTiming,
  opacityTiming,
}: FlowBaseProps & { currency?: string }) {
  const abs = Math.abs(sanitize(value));
  const maximumFractionDigits = abs >= 1_000_000 ? 1 : abs >= 1_000 ? 0 : 0;

  return (
    <FlowNumber
      value={value}
      className={className}
      style={style}
      flash={flash}
      animated={animated}
      transformTiming={transformTiming}
      spinTiming={spinTiming}
      opacityTiming={opacityTiming}
      format={{
        style: 'currency',
        currency,
        notation: abs >= 1_000 ? 'compact' : 'standard',
        maximumFractionDigits,
      }}
    />
  );
}

/** Sync layout transitions when sibling flow numbers move each other. */
export function FlowNumberGroup({ children }: { children: ReactNode }) {
  return <NumberFlowGroup>{children}</NumberFlowGroup>;
}

export { NumberFlowGroup };
