const test = require("node:test");
const assert = require("node:assert/strict");
const path = require("node:path");
const { Client } = require("@modelcontextprotocol/sdk/client/index.js");
const { StdioClientTransport } = require("@modelcontextprotocol/sdk/client/stdio.js");

test("MCP stdio protocol exposes only allowlisted resources and denies reads outside the allowlist", async (t) => {
  const transport = new StdioClientTransport({
    command: process.execPath,
    args: [path.join(__dirname, "..", "index.js")],
    env: {
      ...process.env,
      AWS_REGION: "us-east-1",
      AWS_ACCESS_KEY_ID: "integration-test",
      AWS_SECRET_ACCESS_KEY: "integration-test-secret",
      MCP_ALLOWED_RESOURCES: "aws://ec2/vpcs",
      MCP_EXPECTED_ACCOUNT_ID: "",
    },
  });
  const client = new Client(
    { name: "infrabuddy-mcp-integration-test", version: "1.0.0" },
    { capabilities: {} }
  );

  t.after(async () => {
    await client.close();
  });

  await client.connect(transport);

  const listed = await client.listResources();
  assert.deepEqual(
    listed.resources.map((resource) => resource.uri),
    ["aws://ec2/vpcs"]
  );

  const denied = await client.readResource({ uri: "aws://ec2/subnets" });
  assert.equal(denied.contents.length, 1);
  assert.match(
    JSON.parse(denied.contents[0].text).error,
    /not allowed by MCP_ALLOWED_RESOURCES/
  );
});
