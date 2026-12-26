// Accept a single numeric stat record. No filenames are passed to the tooltip.
function parse(s) {
    if (typeof s !== "string" || s.length > 96 || !/^\d+ \d+ \d+ \d+\s*$/.test(s)) return null
    const parts = s.trim().split(" ").map(Number)
    if (!parts.every(Number.isSafeInteger)) return null
    const block = parts[0], blocks = parts[1], left = parts[2], avail = parts[3]
    if (!block || !blocks || left > blocks || avail > left) return null
    return {total: blocks * block, used: (blocks - left) * block, free: avail * block}
}

function plain(input) {
    return String(input).replace(/[<>]/g, "").slice(0, 180)
}
