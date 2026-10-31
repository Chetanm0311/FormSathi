/** Tiny nanoid replacement — avoids adding another dependency. */
export const nanoid = () => Math.random().toString(36).slice(2) + Date.now().toString(36);
