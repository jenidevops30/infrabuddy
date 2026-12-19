"use strict";

function parseAllowedResources(value) {
  return new Set(
    String(value || "")
      .split(",")
      .map((entry) => entry.trim())
      .filter(Boolean)
  );
}

function isResourceAllowed(uri, allowlist) {
  return allowlist instanceof Set && allowlist.has(uri);
}

module.exports = { parseAllowedResources, isResourceAllowed };
