import assert from "node:assert/strict";
import test from "node:test";
import { csv, escape, quota, rank, SHA, worksheet } from "./domain.ts";
import type { Analysis } from "./domain.ts";
const row = (id: string, built: number, entropy: number): Analysis => ({
  id, name: id, built_up_fraction: built, mean_entropy: entropy, mean_confidence: .8,
  source: "test metadata only", image_sha256: "not-an-image", checkpoint_sha256: SHA,
  fractions: [.1, .1, .1, .1, .1, .1, .1, .3], width: 650, height: 650,
  tiles: 4, elapsed_seconds: 0, completed_at: "", images: { rgb: "", mask: "", overlay: "", confidence: "", entropy: "" },
  review_status: "Belum ditelaah", review_note: "",
});
test("ceil capacity, zero/full and bounds", () => {
  assert.equal(quota(3, 30, "percentage"), 1);
  assert.equal(quota(8, 100, "percentage"), 8);
  assert.equal(quota(8, 0, "percentage"), 0);
  assert.equal(quota(8, 3, "count"), 3);
  assert.throws(() => quota(3, 4, "count"));
});
test("two objectives remain separate; ties use ID; inputs immutable", () => {
  const original = [row("b", .9, .1), row("c", .1, .8), row("a", .9, .2)];
  assert.deepEqual(rank(original, "built", 1).map(r => r.id), ["a", "b", "c"]);
  assert.deepEqual(rank(original, "quality", 1).map(r => r.id), ["c", "a", "b"]);
  assert.deepEqual(original.map(r => r.id), ["b", "c", "a"]);
  assert.equal(rank(original, "quality", 1)[0].status, "Prioritas Verifikasi");
  assert.equal(rank(original, "built", 0).filter(r => r.selected).length, 0);
  assert.equal(rank(original, "built", 3).filter(r => r.selected).length, 3);
});
test("single image has no absolute need label", () => {
  assert.equal(rank([row("a", .8, .2)], "built", 1)[0].status, "Indikator saja · satu lokasi");
});
test("CSV formula safety and HTML escaping for notes/names", () => {
  const input = row("a", .8, .2);
  input.name = "=HYPERLINK(\"example\")";
  input.review_note = "<script>alert(1)</script>";
  const rows = rank([input], "built", 1);
  assert.match(csv(rows, "built", 1), /'=HYPERLINK/);
  const html = worksheet(rows, "built", 1);
  assert.ok(!html.includes("<script>"));
  assert.ok(html.includes("&lt;script&gt;"));
  assert.ok(html.includes(SHA));
  assert.equal(escape('"<x>'), "&quot;&lt;x&gt;");
});
