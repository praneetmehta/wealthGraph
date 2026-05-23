export interface Asset {
  id: number;
  user_id: number;
  module_type: string;
  friendly_name: string;
  currency: string;
  identifier_key: string | null;
  asset_metadata: Record<string, any>;
}

export interface AssetCreate {
  module_type: string;
  currency?: string;
  metadata?: Record<string, any>;
  note?: string;
  trade_date?: string;
}

export interface AssetTypeSchema {
  [key: string]: any;
}

export interface AssetModuleInfo {
  schema: Array<{
    field: string;
    type: string;
    label: string;
    group?: string;
    options?: Array<{ value: string; label: string }>;
  }>;
  refresh_interval: number;
  label: string;
  color: string;
  description?: string;
  class_group?: string | null;
}

export interface AssetTypesResponse {
  modules: Record<string, AssetModuleInfo>;
  taxonomy: Array<{
    id: string;
    label: string;
    description: string;
    modules: string[];
  }>;
}
