/// <reference types="vite/client" />

interface ImportMetaEnv {
  readonly VITE_DRILL_HISTORY?: string;
  readonly VITE_DRILL_COACH?: string;
}

interface ImportMeta {
  readonly env: ImportMetaEnv;
}
