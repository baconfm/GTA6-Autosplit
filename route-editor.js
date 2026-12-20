export function routeEditor({cues, segments, events, primingCues}, profile, savedOrder, save) {
  const original = profile.order;
  const fixedManual = profile.fixedManual ?? [];
  let restored = Array.isArray(savedOrder) ? savedOrder.slice() : [];
  if (new Set(restored).size === restored.length && restored.every(id => original.includes(id))) {
    original.forEach((id, position) => {
      if (!restored.includes(id)) restored.splice(position, 0, id);
    });
  }
  const valid = restored.length === original.length && original.every(index => restored.includes(index));
  let active = valid ? restored : original.slice();
  let draft = active.slice();
  const controls = document.getElementById("route-controls");
  const list = document.getElementById("route-list");
  const status = document.getElementById("route-status");
  const submit = document.getElementById("save-route");
  const hint = document.getElementById("route-hint");
  let busy = false;

  function updateControls() {
    const changed = draft.some((id, position) => id !== active[position]);
    controls.disabled = busy;
    submit.disabled = !changed;
    hint.textContent = busy ? "Saving order…"
      : changed ? "Unsaved changes. Click Save order to apply them."
      : "The displayed order is active in the companion.";
  }

  function describe(name, manual) {
    const {start, end} = events[name] ?? {};
    const labels = [name];
    if (start != null) labels.push("Start · " + (start === "map" ? "Map updated" : cues[start][0]));
    if (manual) labels.push(manual);
    else if (end === "cashSkip") labels.push("End · Grab the cash → Skip");
    else if (end != null) {
      const prime = primingCues?.[cues[end][1]];
      labels.push("End · " + (prime && !cues[end][0].includes(prime[1]) ? prime[1] + " → " : "") + cues[end][0]);
    }
    return labels.join(" | ");
  }

  function render() {
    list.replaceChildren();
    const movableRows = [];
    draft.forEach((id, position) => {
      const row = document.createElement("li");
      const description = document.createElement("span");
      description.textContent = describe(segments[id]);
      row.append(description);
      for (const [label, offset] of [["↑", -1], ["↓", 1]]) {
        const button = document.createElement("button");
        const target = position + offset;
        button.type = "button";
        button.textContent = label;
        button.setAttribute("aria-label", `Move ${segments[id]} ${offset < 0 ? "up" : "down"}`);
        button.disabled = target < 0 || target >= draft.length;
        button.onclick = () => {
          status.textContent = "";
          [draft[position], draft[target]] = [draft[target], draft[position]];
          render();
          const buttons = list.querySelectorAll("li[data-movable]")[target].querySelectorAll("button");
          const direction = offset < 0 ? 0 : 1;
          (buttons[direction].disabled ? buttons[1 - direction] : buttons[direction]).focus();
        };
        row.append(button);
      }
      row.dataset.movable = "";
      movableRows.push(row);
    });
    for (const [position, name] of fixedManual) {
      const row = document.createElement("li");
      row.textContent = `${name} · Manual split`;
      movableRows.splice(position, 0, row);
    }
    list.append(...movableRows);
    for (const id of profile.chapter2Order ?? []) {
      const row = document.createElement("li");
      row.textContent = id === null ? describe("Discharge Time")
        : typeof id === "string" ? describe(id, "Manual split") : describe(segments[id]);
      list.append(row);
    }
    for (const [name, cue] of profile.manual) {
      const row = document.createElement("li");
      row.textContent = describe(name, cue);
      list.append(row);
    }
    updateControls();
  }

  document.getElementById("reset-route").onclick = () => {
    status.textContent = "";
    draft = original.slice();
    render();
  };
  submit.onclick = async () => {
    busy = true;
    updateControls();
    try {
      await save(draft);
      active = draft.slice();
      status.textContent = "Saved. Match this order in LiveSplit.";
    } catch (error) {
      status.textContent = error.message;
    } finally {
      busy = false;
      render();
    }
  };
  render();
  return {
    // A start can advance into its mission only while the previous row is active.
    plan(order, position) {
      const nameAt = i => {
        const id = order[i];
        if (id === undefined) return profile.manual[i - order.length]?.[0];
        if (id === null) return fixedManual.find(([index]) => index === i)?.[1] ?? "Discharge Time";
        return typeof id === "string" ? id : segments[id];
      };
      const name = nameAt(position);
      if (typeof order[position] !== "number") return {name};
      const next = nameAt(position + 1);
      return {name, next, end: events[name]?.end, start: events[next]?.start};
    },
    order() {
      const positions = active.slice();
      for (const [position] of fixedManual) positions.splice(position, 0, null);
      return positions.concat(profile.chapter2Order ?? []);
    }
  };
}
