import globals from "globals";
export default [{files:["frontend/**/*.{jsx,js}","tests/e2e/**/*.cjs"],languageOptions:{parserOptions:{ecmaFeatures:{jsx:true}},globals:{...globals.browser,...globals.worker,...globals.node,Tesseract:"readonly",printedDraft:"readonly"}},rules:{"no-undef":"error","no-unreachable":"error","no-duplicate-case":"error","no-dupe-keys":"error"}}];
