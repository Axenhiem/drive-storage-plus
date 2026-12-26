const assert = require("node:assert/strict")
const vm = require("node:vm")
const fs = require("node:fs")
const path = require("node:path")
const api = {}
vm.runInNewContext(fs.readFileSync(path.join(__dirname, "../Reading.js"), "utf8"), api)
const sample = api.parse("1000000 900000 100000 99999\n")
assert.equal(sample.used, 800e9)
assert.equal(sample.free, 99999e6)
assert.equal(sample.total, 900e9)
for (const bad of ["", "1 0 0 0", "1 1 2 1", "1 2 0 1", "1 1 0 -1", "4 2 2 1\nname", "<b>Hi</b>", null]) {
    assert.equal(api.parse(bad), null)
}
assert.doesNotMatch(api.plain("<img src='file:///x'><b>Markup</b>"), /[<>]/)
console.log("Widget totals, reserved blocks, invalid input and plain text checks passed.")
