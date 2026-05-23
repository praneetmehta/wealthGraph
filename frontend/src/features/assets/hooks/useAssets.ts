import { useQuery, useMutation, useQueryClient, keepPreviousData } from '@tanstack/react-query';
import { useMemo } from 'react';
import assetService, { type AssetValue, type AssetCreateResponse, type Transaction, type TransactionCreate, type CashCurrentValueUpdate, type CashCurrentValueResponse, type TransactionUpdate, type ManualCurrentValueUpdate } from '../services/assetService';
import type { Asset, AssetCreate, AssetTypesResponse } from '@app-types/asset';
import { FALLBACK_TAXONOMY } from '@/constants/assetTaxonomy';
import { toast } from 'react-hot-toast';
import useDisplayCurrencyStore from '@store/useDisplayCurrencyStore';

export const useAssets = () => {
  const queryClient = useQueryClient();
  const displayCurrency = useDisplayCurrencyStore((s) => s.displayCurrency);

  const assetsQuery = useQuery<Asset[]>({
    queryKey: ['assets'],
    queryFn: assetService.listAssets,
  });

  const assetTypesQuery = useQuery<AssetTypesResponse>({
    queryKey: ['asset-types'],
    queryFn: assetService.getAssetTypes,
  });

  const currentValuesQuery = useQuery<AssetValue[]>({
    queryKey: ['asset-current-values', displayCurrency],
    queryFn: () => assetService.getCurrentValues(displayCurrency),
    staleTime: Infinity, // managed by SSE / fallback polling
    placeholderData: keepPreviousData,
  });

  const refreshValuesMutation = useMutation<AssetValue[], Error>({
    mutationFn: () => assetService.getCurrentValues(displayCurrency),
    onSuccess: (data) => {
      queryClient.setQueryData(['asset-current-values', displayCurrency], data);
    },
    onError: (error) => {
      toast.error(`Failed to refresh values: ${error.message}`);
    },
  });

  const recordTransactionMutation = useMutation<Transaction, Error, { assetId: number; body: TransactionCreate }>({
    mutationFn: ({ assetId, body }) => assetService.recordTransaction(assetId, body),
    onSuccess: (_data, { assetId }) => {
      queryClient.invalidateQueries({ queryKey: ['assets'] });
      queryClient.invalidateQueries({ queryKey: ['asset-current-values'] });
      queryClient.invalidateQueries({ queryKey: ['analytics'] });
      queryClient.invalidateQueries({ queryKey: ['transactions', assetId] });
      toast.success('Transaction recorded');
    },
    onError: (error) => {
      toast.error(`Error: ${error.message}`);
    },
  });

  const updateCashCurrentValueMutation = useMutation<CashCurrentValueResponse, Error, { assetId: number; body: CashCurrentValueUpdate }>({
    mutationFn: ({ assetId, body }) => assetService.updateCashCurrentValue(assetId, body),
    onSuccess: (_data, { assetId }) => {
      queryClient.invalidateQueries({ queryKey: ['assets'] });
      queryClient.invalidateQueries({ queryKey: ['asset-current-values'] });
      queryClient.invalidateQueries({ queryKey: ['analytics'] });
      queryClient.invalidateQueries({ queryKey: ['transactions', assetId] });
      toast.success('Current value updated');
    },
    onError: (error) => {
      toast.error(`Error: ${error.message}`);
    },
  });

  const createAssetMutation = useMutation<AssetCreateResponse, Error, AssetCreate>({
    mutationFn: assetService.createAsset,
    onSuccess: (data) => {
      queryClient.invalidateQueries({ queryKey: ['assets'] });
      queryClient.invalidateQueries({ queryKey: ['asset-current-values'] });
      queryClient.invalidateQueries({ queryKey: ['analytics'] });
      queryClient.invalidateQueries({ queryKey: ['transactions', data.asset.id] });
      if (data.action === 'transaction_added') {
        toast.success('Added to your existing position');
      } else {
        toast.success('New position created');
      }
    },
    onError: (error) => {
      toast.error(`Error: ${error.message}`);
    },
  });

  const deleteAssetMutation = useMutation<void, Error, number>({
    mutationFn: assetService.deleteAsset,
    onSuccess: (_data, assetId) => {
      queryClient.invalidateQueries({ queryKey: ['assets'] });
      queryClient.invalidateQueries({ queryKey: ['asset-current-values'] });
      queryClient.invalidateQueries({ queryKey: ['analytics'] });
      queryClient.invalidateQueries({ queryKey: ['transactions', assetId] });
      queryClient.invalidateQueries({ queryKey: ['snapshots'] });
      toast.success('Asset deleted');
    },
    onError: (error) => {
      toast.error(`Error deleting asset: ${error.message}`);
    },
  });

  const deleteTransactionMutation = useMutation<void, Error, { assetId: number; txId: number }>({
    mutationFn: ({ assetId, txId }) => assetService.deleteTransaction(assetId, txId),
    onSuccess: (_data, { assetId }) => {
      queryClient.invalidateQueries({ queryKey: ['transactions', assetId] });
      queryClient.invalidateQueries({ queryKey: ['asset-current-values'] });
      queryClient.invalidateQueries({ queryKey: ['analytics'] });
      queryClient.invalidateQueries({ queryKey: ['assets'] });
      toast.success('Transaction deleted');
    },
    onError: (error) => {
      toast.error(`Error deleting transaction: ${error.message}`);
    },
  });

  const updateTransactionMutation = useMutation<Transaction, Error, { assetId: number; txId: number; body: TransactionUpdate }>({
    mutationFn: ({ assetId, txId, body }) => assetService.updateTransaction(assetId, txId, body),
    onSuccess: (_data, { assetId }) => {
      queryClient.invalidateQueries({ queryKey: ['transactions', assetId] });
      queryClient.invalidateQueries({ queryKey: ['asset-current-values'] });
      queryClient.invalidateQueries({ queryKey: ['analytics'] });
      queryClient.invalidateQueries({ queryKey: ['assets'] });
      toast.success('Transaction updated');
    },
    onError: (error) => {
      toast.error(`Error: ${error.message}`);
    },
  });

  const updateManualCurrentValueMutation = useMutation<CashCurrentValueResponse, Error, { assetId: number; body: ManualCurrentValueUpdate }>({
    mutationFn: ({ assetId, body }) => assetService.updateManualCurrentValue(assetId, body),
    onSuccess: (_data, { assetId }) => {
      queryClient.invalidateQueries({ queryKey: ['assets'] });
      queryClient.invalidateQueries({ queryKey: ['asset-current-values'] });
      queryClient.invalidateQueries({ queryKey: ['analytics'] });
      queryClient.invalidateQueries({ queryKey: ['transactions', assetId] });
      toast.success('Current value updated');
    },
    onError: (error) => {
      toast.error(`Error: ${error.message}`);
    },
  });

  const updateAssetMutation = useMutation<
    Asset,
    Error,
    { assetId: number; friendly_name?: string; category?: string }
  >({
    mutationFn: ({ assetId, friendly_name, category }) =>
      assetService.updateAsset(assetId, { friendly_name, category }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['assets'] });
      queryClient.invalidateQueries({ queryKey: ['asset-current-values'] });
      queryClient.invalidateQueries({ queryKey: ['analytics'] });
      toast.success('Display name updated');
    },
    onError: (error) => {
      toast.error(`Error: ${error.message}`);
    },
  });

  // Only include assets that have a live value entry (zero-position assets are excluded
  // by the backend and should not appear in the UI)
  const assetsWithValues = useMemo(() => {
    const assets = assetsQuery.data ?? [];
    const values = currentValuesQuery.data;
    return assets.map((asset) => {
      const live = values?.find((v) => v.asset_id === asset.id);
      return { ...asset, live };
    });
  }, [assetsQuery.data, currentValuesQuery.data]);

  return {
    assets: assetsQuery.data ?? [],
    assetsWithValues,
    assetTypes: assetTypesQuery.data?.modules ?? {},
    taxonomy: assetTypesQuery.data?.taxonomy ?? FALLBACK_TAXONOMY,
    moduleMeta: assetTypesQuery.data?.modules ?? {},
    currentValues: currentValuesQuery.data ?? [],
    isLoading: assetsQuery.isLoading,
    isValuesLoading: currentValuesQuery.isLoading,
    isRefreshingValues: refreshValuesMutation.isPending,
    refreshValues: refreshValuesMutation.mutate,
    invalidateAssets: () => {
      queryClient.invalidateQueries({ queryKey: ['assets'] });
      queryClient.invalidateQueries({ queryKey: ['asset-current-values'] });
      queryClient.invalidateQueries({ queryKey: ['analytics'] });
    },
    isCreating: createAssetMutation.isPending,
    isRecordingTransaction: recordTransactionMutation.isPending,
    isUpdatingCashCurrentValue: updateCashCurrentValueMutation.isPending,
    isUpdatingManualCurrentValue: updateManualCurrentValueMutation.isPending,
    isUpdatingTransaction: updateTransactionMutation.isPending,
    isDeleting: deleteAssetMutation.isPending,
    isDeletingTransaction: deleteTransactionMutation.isPending,
    isUpdatingAsset: updateAssetMutation.isPending,
    createAsset: createAssetMutation.mutateAsync,
    recordTransaction: recordTransactionMutation.mutateAsync,
    updateCashCurrentValue: updateCashCurrentValueMutation.mutateAsync,
    updateManualCurrentValue: updateManualCurrentValueMutation.mutateAsync,
    updateTransaction: updateTransactionMutation.mutateAsync,
    updateAsset: updateAssetMutation.mutateAsync,
    deleteAsset: deleteAssetMutation.mutateAsync,
    deleteTransaction: deleteTransactionMutation.mutate,
  };
};

/**
 * Fetches the full transaction history for a single asset.
 * Enabled only when assetId is defined.
 */
export const useTransactions = (assetId: number | undefined) => {
  return useQuery<Transaction[]>({
    queryKey: ['transactions', assetId],
    queryFn: () => assetService.getTransactions(assetId!),
    enabled: assetId !== undefined,
  });
};
