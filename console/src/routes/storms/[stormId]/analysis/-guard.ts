// Model internals are for signed-in users only (#lib/server/require-sign-in);
// anemoi-api-real refuses the data behind them to anyone else too
// (docker/api/src/routing.ts).
export { requireSignIn as guard } from "#lib/server/require-sign-in.ts";
