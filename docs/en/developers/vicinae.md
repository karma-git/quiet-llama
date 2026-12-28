# Developing the Vicinae extension

The [manifest](../../../vicinae/freefall/package.json) maps commands to TypeScript entry points in [src](../../../vicinae/freefall/src). `run-task.tsx` owns the form and `dashboard.tsx` owns Control Center. The two no-view entry points are `stop-agent.ts` and `voice-toggle.ts`.

[freefall.ts](../../../vicinae/freefall/src/freefall.ts) resolves executables, builds argument lists, manages the loopback Brain and tracks runs. Actuating modes close the launcher before capture. Dry-run can stream output in a detail view. Keep the owner token out of command lines and logs.

## Check a change

Use Node.js 22. Start with the checks that do not install the extension.

```sh
cd vicinae/freefall
npm ci
npm run lint
npm run typecheck
npm test
```

Extend [the tests](../../../vicinae/freefall/src/freefall.test.ts) for invalid targets, quoted task text, stopped processes and missing binaries. Use temporary files and fake commands for negative cases. A test should never stop the user's Brain or toggle a real microphone.

`npm run build` installs into your local extension directory. `npm run dev` watches changes in Vicinae. Check `vicinae cmd ls | grep freefall` and open Control Center to verify registration. [CI](../../../.github/workflows/vicinae-freefall.yml) also runs the build on a clean runner.

[User guide](../../../vicinae/freefall/README.md) · [Agent integration](skills.md)
