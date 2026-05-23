import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import snapshotService, {
  type Snapshot,
  type SnapshotBackfillRequest,
  type SnapshotInterval,
} from '../services/snapshotService';
import useDisplayCurrencyStore from '@store/useDisplayCurrencyStore';
import { toast } from 'react-hot-toast';

export const snapshotQueryKeys = {
  history: (currency: string) => ['snapshot-history', currency] as const,
};

export const useSnapshots = () => {
  const queryClient = useQueryClient();
  const displayCurrency = useDisplayCurrencyStore((s) => s.displayCurrency);

  const historyQuery = useQuery<Snapshot[]>({
    queryKey: snapshotQueryKeys.history(displayCurrency),
    queryFn: () => snapshotService.getHistory(displayCurrency),
    staleTime: 5 * 60_000,
    refetchOnWindowFocus: false,
  });

  const invalidateSnapshotQueries = () => {
    queryClient.invalidateQueries({ queryKey: ['snapshot-history'] });
    queryClient.invalidateQueries({ queryKey: ['analytics'] });
  };

  const triggerSnapshotMutation = useMutation<Snapshot, Error>({
    mutationFn: snapshotService.triggerSnapshot,
    onSuccess: (data) => {
      invalidateSnapshotQueries();
      toast.success(`Net worth updated: ${data.total_value.toFixed(2)} ${displayCurrency}`);
    },
    onError: (error) => {
      toast.error(`Failed to save snapshot: ${error.message}`);
    },
  });

  const deleteSnapshotMutation = useMutation<void, Error, number>({
    mutationFn: snapshotService.deleteSnapshot,
    onSuccess: () => {
      invalidateSnapshotQueries();
      toast.success('Snapshot deleted');
    },
    onError: (error) => {
      toast.error(`Failed to delete snapshot: ${error.message}`);
    },
  });

  const backfillSnapshotsMutation = useMutation({
    mutationFn: (body: SnapshotBackfillRequest) => snapshotService.backfillSnapshots(body),
    onSuccess: (result) => {
      invalidateSnapshotQueries();
      toast.success(`Backfilled ${result.created} ${result.interval} snapshot${result.created === 1 ? '' : 's'}`);
    },
    onError: (error: Error) => {
      toast.error(`Backfill failed: ${error.message}`);
    },
  });

  const latestSnapshot = historyQuery.data?.[0] ?? null;

  return {
    history: historyQuery.data ?? [],
    latestSnapshot,
    displayCurrency,
    isLoading: historyQuery.isLoading,
    isSavingSnapshot: triggerSnapshotMutation.isPending,
    isDeletingSnapshot: deleteSnapshotMutation.isPending,
    isBackfilling: backfillSnapshotsMutation.isPending,
    saveSnapshot: triggerSnapshotMutation.mutate,
    deleteSnapshot: deleteSnapshotMutation.mutate,
    backfillSnapshots: backfillSnapshotsMutation.mutate,
  };
};

export const MONTHLY_SPAN_OPTIONS = [6, 12, 24, 36, 60, 120] as const;
export const YEARLY_SPAN_OPTIONS = [1, 3, 5, 10, 20] as const;

export function defaultSpanForInterval(interval: SnapshotInterval): number {
  return interval === 'yearly' ? 5 : 12;
}
