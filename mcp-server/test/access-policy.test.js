const test = require("node:test");
const assert = require("node:assert/strict");
const { parseAllowedResources, isResourceAllowed } = require("../access-policy");

test("resource allowlist parses exact comma-separated URIs", () => {
  const allowlist = parseAllowedResources("aws://ec2/vpcs, aws://rds/db-instances ,,");
  assert.equal(allowlist.size, 2);
  assert.equal(isResourceAllowed("aws://ec2/vpcs", allowlist), true);
  assert.equal(isResourceAllowed("aws://ec2/subnets", allowlist), false);
});

test("empty or missing allowlist denies all resource reads", () => {
  assert.equal(isResourceAllowed("aws://ec2/vpcs", parseAllowedResources("")), false);
  assert.equal(isResourceAllowed("aws://ec2/vpcs", parseAllowedResources(undefined)), false);
});

test("matching is exact and rejects prefix or malformed URIs", () => {
  const allowlist = parseAllowedResources("aws://ec2/vpcs");
  assert.equal(isResourceAllowed("aws://ec2/vpcs/extra", allowlist), false);
  assert.equal(isResourceAllowed("AWS://ec2/vpcs", allowlist), false);
});
