// @vitest-environment node
import { readFile } from "node:fs/promises";
import { fileURLToPath } from "node:url";
import postcss from "postcss";
import { beforeAll, describe, expect, it } from "vitest";
import config from "../../postcss.config.js";

let compiled: postcss.Root;

beforeAll(async () => {
  const path = fileURLToPath(new URL("./globals.css", import.meta.url));
  compiled = (await postcss(config.plugins).process(await readFile(path, "utf8"), { from: path })).root;
});

function declarations(selector: string) {
  const values: Record<string, string> = {};
  compiled.walkRules(selector, (rule) => {
    for (const node of rule.nodes) {
      if (node.type === "decl") values[node.prop] = node.value;
    }
  });
  return values;
}

describe("Tailwind 4 application styling", () => {
  it("test_preserves_the_custom_surface_and_accent_colors", () => {
    expect(declarations(".bg-surface-1")["background-color"]).toBe("light-dark(#ffffff, #16191f)");
    expect(declarations(".text-accent").color).toBe("light-dark(#0672ea, #76b6ff)");
  });

  it("test_composes_the_shared_button_utility_with_variant_colors", () => {
    const primary = declarations(".btn-primary");
    const secondary = declarations(".btn-secondary");
    expect(primary["background-color"]).toBe("#0672ea");
    expect(secondary["background-color"]).toBe("light-dark(#eff1f5, #252a32)");
    expect(primary["padding-inline"]).toBeTruthy();
    expect(secondary["padding-inline"]).toBe(primary["padding-inline"]);
    expect(primary["border-radius"]).toBeTruthy();
  });

  it("test_preserves_the_disabled_select_dimming", () => {
    expect(declarations("select.input:disabled").opacity).toBe("0.7");
  });

  it("test_preserves_input_borders_and_the_button_pointer", () => {
    const input = declarations(".input");
    expect(input["background-color"]).toBe("light-dark(var(--color-white), #16191f)");
    expect(input["border-color"]).toBe("light-dark(#e4e7ed, #353b46)");
    expect(compiled.toString()).toMatch(/cursor:\s*pointer/);
  });
});
