// Preloaded into the commands that seed a store: the clock starts at VB_SEED_MS and still runs, so a wait can end.
const offset = Number(process.env.VB_SEED_MS) - Date.now();
const RealDate = Date;
globalThis.Date = class extends RealDate {
  constructor(...args) {
    super(...(args.length ? args : [RealDate.now() + offset]));
  }

  static now() {
    return RealDate.now() + offset;
  }
};
