'use strict';
// Legacy Pages bookmarks are navigation only. Never load the editor or credentials here.
const workspace = document.getElementById('workspace');
const target = new URL(workspace.href);
const params = new URLSearchParams(location.search);
const publicFields = {
  lang: /^(he|en)$/,
  section: /^R\d+L\d+$/,
  track: /^(statute|judgment|link|opinion)$/,
  input: /^(ai|manual)$/,
  follow: /^1405$/,
  case: /^\d+\/\d+$/,
  decision: /^[a-f0-9]{64}$/,
  cites: /^[א-ת״"׳' ]+\d+\/\d+$/,
  discover: /^1$/
};
for (const [key, pattern] of Object.entries(publicFields)) {
  const value = params.get(key);
  if (value && value.length <= 80 && pattern.test(value)) target.searchParams.set(key, value);
}
workspace.href = target.href;
if (window === top) location.replace(target.href);
