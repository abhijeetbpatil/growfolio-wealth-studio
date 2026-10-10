import { safeRedirect } from './route-utils'

describe('safeRedirect', () => {
  it('keeps same-app paths', () => {
    expect(safeRedirect('/profile?tab=1')).toBe('/profile?tab=1')
  })

  it.each([undefined, '', 'https://evil.example', '//evil.example', 'javascript:alert(1)'])(
    'rejects %s',
    (target) => {
      expect(safeRedirect(target)).toBe('/dashboard')
    },
  )
})
