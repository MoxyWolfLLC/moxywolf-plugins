---
type: "Rule"
title: "\"use server\" files may only export async functions U+2014 tsc won't catch it"
x-moxywolf-applies-to: ["write-code"]
x-moxywolf-outcome: "check"
x-moxywolf-unneeded-when: "type checking reports it"
x-moxywolf-forbids: {"in": "file", "pattern": "(?s)\\A\\s*[\\\"']use server[\\\"'].*?\\nexport (?:const|let|var) \\w+[^=\\n]*=\\s*(?:[\\[{\\\"'`\\d]|new |true\\b|false\\b)", "miss": "\"use server\";\nexport const LIMITS = { a: 1 };\n", "ok": "\"use server\";\nconst LIMITS = { a: 1 };\nexport const save = async () => LIMITS;\n", "do": "Move the shared value to a plain module.", "path": "\\.[jt]sx?$", "at": "/r/src/actions.ts"}
x-moxywolf-source: "\"a `const` export from an actions file passes `tsc --noEmit` but fails `next build` on Vercel (\"can only export async functions, found object\"), breaking every deploy behind it.\" (2026-07-02)"
x-moxywolf-prose-home: "`_shared-memory/feedback_use_server_files_async_function_exports_only.md`"
x-moxywolf-check: "`plugins/gstack-execution/scripts/rules.py hook` (one shared check; its pattern and both examples are in this rule's file)"
x-moxywolf-status: "enforced"
---
