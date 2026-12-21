import assert from "node:assert/strict";
import { fileURLToPath } from "node:url";
import { Client } from "@modelcontextprotocol/client";
import { StdioClientTransport } from "@modelcontextprotocol/client/stdio";

const script = fileURLToPath(new URL("./contribute.mjs", import.meta.url));
for (const publish of [false, true]) {
  const client = new Client({ name: "contribution-test", version: "1.0.0" });
  try {
    await client.connect(new StdioClientTransport({
      command: process.execPath, args: [script, ...(publish ? ["--publish"] : [])],
    }));
    const { tools } = await client.listTools();
    const expected = ["status", "tasks", "validate"];
    if (publish) expected.push("claim", "submit");
    assert.deepEqual(tools.map(t => t.name).sort(), expected.sort());
    const status = await client.callTool({ name: "status", arguments: {} });
    assert.match(status.content[0].text, /staged numbered sections/);
    for (const [name, args] of [
      ["tasks", { size: 2, offline: true }],
      ["tasks", { size: 5, claim: true }],
      ["validate", { keys: ["--help"] }],
      ["validate", { keys: ["R1L1"] }],
      ["claim", { keys: ["R1L1"] }],
      ["submit", { keys: ["R1L1"], public_post_approved: false }],
    ]) {
      if (!expected.includes(name)) {
        await assert.rejects(client.callTool({ name, arguments: args }), /not found/);
        continue;
      }
      const result = await client.callTool({ name, arguments: args });
      assert.equal(result.isError, true, JSON.stringify(result));
    }
  } finally {
    await client.close();
  }
}
console.log("PASS local contribution tools, publish opt-in, CLI errors and input validation");
