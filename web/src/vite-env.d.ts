/// <reference types="vite/client" />

interface ImportMetaEnv {
  readonly VITE_API_URL?: string;
  readonly VITE_FLAGSMITH_API_URL?: string;
  readonly VITE_CODEFLOW_FLAGSMITH_ENV_KEY?: string;
  readonly VITE_HOSTED_DEMO?: string;
  // Variant shown when Flagsmith is unreachable: url_import (default) or github_signin.
  readonly VITE_GITHUB_SIGNIN_FALLBACK?: string;
  // Flow used when Flagsmith is unavailable: a, b or c (default: today's UI).
  readonly VITE_APP_FLOW_FALLBACK?: string;
  // Sign-in layout used with a fallback flow: a, b or c (default: the fallback flow).
  readonly VITE_UI_SIGNIN_LAYOUT_FALLBACK?: string;
}

interface ImportMeta {
  readonly env: ImportMetaEnv;
}
