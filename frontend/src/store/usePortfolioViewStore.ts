import { create } from 'zustand';
import { persist } from 'zustand/middleware';

interface PortfolioViewState {
  hideZeroHoldings: boolean;
  setHideZeroHoldings: (hide: boolean) => void;
  toggleHideZeroHoldings: () => void;
}

const usePortfolioViewStore = create<PortfolioViewState>()(
  persist(
    (set, get) => ({
      hideZeroHoldings: false,
      setHideZeroHoldings: (hide) => set({ hideZeroHoldings: hide }),
      toggleHideZeroHoldings: () => set({ hideZeroHoldings: !get().hideZeroHoldings }),
    }),
    { name: 'wealthgraph-portfolio-view' },
  ),
);

export default usePortfolioViewStore;
