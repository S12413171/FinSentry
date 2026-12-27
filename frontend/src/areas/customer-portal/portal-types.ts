import type { Account, CurrentUser, Grievance, Transaction } from "../../api";

export type PortalView = "overview" | "assistant" | "transfer" | "support";

export type PortalPageProps = {
  token: string;
  accounts: Account[];
  onNavigate: (view: PortalView) => void;
  onRefresh: () => void;
};

export type OverviewProps = PortalPageProps & {
  user: CurrentUser;
  transactions: Transaction[];
  selectedAccount: string;
  activityLoading: boolean;
  loading: boolean;
  loadError: string;
  onRetry: () => void;
  onSelectAccount: (id: string) => void;
};

export type SupportProps = PortalPageProps & {
  grievances: Grievance[];
};
