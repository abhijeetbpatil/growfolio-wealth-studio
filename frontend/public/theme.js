// Apply the saved theme before first paint so there is no light/dark flash.
try {
  var t = localStorage.getItem('gf-theme')
  if (t === 'dark' || (t !== 'light' && matchMedia('(prefers-color-scheme: dark)').matches))
    document.documentElement.classList.add('dark')
} catch (e) {}
