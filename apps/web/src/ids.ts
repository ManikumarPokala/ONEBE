/** Crockford base32 entity ID helper matching `contracts/schemas/common.schema.json#/$defs/id`. */

const CROCKFORD = "0123456789ABCDEFGHJKMNPQRSTVWXYZ";

export function newEntityId(prefix: "mod" | "les" | "itm"): string {
  const bytes = new Uint8Array(16);
  crypto.getRandomValues(bytes);
  let timestamp = BigInt(Date.now());
  let out = "";
  for (let i = 9; i >= 0; i -= 1) {
    const ch = CROCKFORD[Number(timestamp & 31n)] ?? "0";
    out = ch + out;
    timestamp >>= 5n;
  }
  for (let i = 0; i < 16; i += 1) {
    const ch = CROCKFORD[(bytes[i] ?? 0) & 31] ?? "0";
    out += ch;
  }
  return `${prefix}_${out.slice(0, 26)}`;
}
