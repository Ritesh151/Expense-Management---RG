export type Locale = "en" | "gu";

export interface TranslationDictionary {
  common: {
    appName: string;
    save: string;
    saving: string;
    cancel: string;
    edit: string;
    delete: string;
    archive: string;
    restore: string;
    duplicate: string;
    create: string;
    creating: string;
    search: string;
    filter: string;
    filters: string;
    reset: string;
    retry: string;
    loading: string;
    back: string;
    next: string;
    previous: string;
    actions: string;
    status: string;
    date: string;
    amount: string;
    currency: string;
    notes: string;
    description: string;
    confirm: string;
    close: string;
    noData: string;
    active: string;
    archived: string;
    paused: string;
    completed: string;
    upcoming: string;
    txSingular: string;
    txPlural: string;
  };
  nav: {
    overview: string;
    transactions: string;
    income: string;
    expenses: string;
    budgets: string;
    recurring: string;
    categories: string;
    accounts: string;
    analytics: string;
    reports: string;
    profile: string;
    sessions: string;
    signOut: string;
    signedOutTitle: string;
    signedOutDescription: string;
    workspace: string;
    notifications: string;
    notificationsHint: string;
    searchWorkspace: string;
    languageLabel: string;
    openMenu: string;
    openProfileMenu: string;
  };
  auth: {
    loginTitle: string;
    registerTitle: string;
    email: string;
    password: string;
    fullName: string;
    signIn: string;
    signUp: string;
    forgotPassword: string;
    resetPassword: string;
    verifyEmail: string;
  };
  dashboard: {
    welcome: string;
    totalBalance: string;
    totalIncome: string;
    totalExpenses: string;
    netSavings: string;
  };
  accounts: {
    title: string;
    subtitle: string;
    addAccount: string;
    transfer: string;
    totalAssets: string;
    totalLiabilities: string;
    netWorth: string;
    activeAccounts: string;
  };
  categories: {
    title: string;
    subtitle: string;
    incomeCategories: string;
    expenseCategories: string;
    newCategory: string;
  };
  budgets: {
    title: string;
    subtitle: string;
    createBudget: string;
    totalBudget: string;
    totalSpent: string;
    remainingBudget: string;
    overspent: string;
    settings: string;
    analytics: string;
  };
  transactions: {
    title: string;
    subtitle: string;
    exportCsv: string;
    saveFilter: string;
    netCashFlow: string;
    totalTransfers: string;
    noResults: string;
  };
  analytics: {
    title: string;
    subtitle: string;
    savingsRate: string;
    insights: string;
    reportsTitle: string;
    reportsSubtitle: string;
  };
  recurring: {
    title: string;
    subtitle: string;
    newSchedule: string;
    calendar: string;
    history: string;
    forecastDisclaimer: string;
  };
  errors: {
    generic: string;
    unauthorized: string;
    notFound: string;
    validation: string;
    conflict: string;
    network: string;
  };
}

type Join<K, P> = K extends string
  ? P extends string
    ? `${K}.${P}`
    : never
  : never;

export type TranslationKey = {
  [K in keyof TranslationDictionary]: Join<K, keyof TranslationDictionary[K]>;
}[keyof TranslationDictionary];
