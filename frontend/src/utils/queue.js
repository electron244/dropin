/** Pure queue rules, kept apart from the audio element so they can be tested. */
export function shuffleAfter(queue, index, random = Math.random) {
  const head = queue.slice(0, index + 1);
  const rest = queue.slice(index + 1);
  for (let i = rest.length - 1; i > 0; i--) {
    const j = Math.floor(random() * (i + 1));
    [rest[i], rest[j]] = [rest[j], rest[i]];
  }
  return [...head, ...rest];
}
/** Which item plays next. `ended` means the track finished on its own. Returns -1 at the end. */
export function nextIndex({ queue, index, repeat }, ended) {
  if (!queue.length) return -1;
  if (ended && repeat === 'one') return index;
  if (index + 1 < queue.length) return index + 1;
  return repeat === 'all' ? 0 : -1;
}
export function removeAt(queue, index, at) {
  const next = queue.filter((_, i) => i !== at);
  return { queue: next, index: at < index ? index - 1 : Math.min(index, next.length - 1) };
}
export function move(list, from, to) {
  if (to < 0 || to >= list.length) return list;
  const out = [...list];
  out.splice(to, 0, ...out.splice(from, 1));
  return out;
}
