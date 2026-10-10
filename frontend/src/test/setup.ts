import '@testing-library/jest-dom/vitest'

// jsdom has no scrollTo; the router calls it for scroll restoration.
window.scrollTo = () => {}

// Nor scrollIntoView; the copilot keeps the newest message in view with it.
Element.prototype.scrollIntoView = () => {}
