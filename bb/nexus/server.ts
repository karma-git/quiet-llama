import { execFile } from "node:child_process";
import { mkdir, writeFile } from "node:fs/promises";
import { join } from "node:path";
import { promisify } from "node:util";
import { defineRpcContract, type BbPluginApi } from "@get-bb/plugin-sdk";
import { z } from "zod";

const color = z.string().regex(/^#[0-9a-f]{6}$/i);
export const rpcContract = defineRpcContract({
  savePalette: {
    input: z.object({ name: z.string().regex(/^[a-z][a-z0-9-]{0,47}$/), accent: color, canvas: color }),
    output: z.string(),
  },
});

export default function nexus(bb: BbPluginApi) {
  bb.rpc.register(rpcContract, {
    async savePalette({ name, accent, canvas }) {
      const preset = await bb.sdk.theme.resolve({ themeId: "plugin:nexus:nexus" });
      if (!preset.customCss) throw new Error("Nexus palette unavailable");
      const css = preset.customCss.replace(/(\.dark\s*\{)([^}]+)/, (_, block, rules: string) =>
        block + rules.replace(/--primary:[^;]+;/, `--primary: ${accent};`)
          .replace(/--canvas:[^;]+;/, `--canvas: ${canvas};`));
      const { stdout } = await promisify(execFile)(process.env.BB_CLI ?? "bb", ["theme", "dir"]);
      const root = stdout.trim();
      await mkdir(root, { recursive: true });
      const dir = join(root, name);
      try { await mkdir(dir); }
      catch (error) {
        if ((error as NodeJS.ErrnoException).code === "EEXIST") throw new Error("Choose an unused palette name");
        throw error;
      }
      await writeFile(join(dir, "theme.css"), css, { flag: "wx" });
      return name;
    },
  });
}
