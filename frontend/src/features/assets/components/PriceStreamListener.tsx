import { usePriceStream } from '../hooks/usePriceStream';

/** Mounts the SSE price stream without adding hooks to AppLayout. */
export default function PriceStreamListener() {
  usePriceStream();
  return null;
}
