import { actionOptions } from './audit'

describe('actionOptions', () => {
  it('offers one prefix choice per area, then each exact action', () => {
    expect(actionOptions(['wallet.debit', 'auth.login', 'wallet.credit'])).toEqual([
      { value: 'auth.', label: 'Every auth event' },
      { value: 'wallet.', label: 'Every wallet event' },
      { value: 'auth.login', label: 'auth.login' },
      { value: 'wallet.credit', label: 'wallet.credit' },
      { value: 'wallet.debit', label: 'wallet.debit' },
    ])
  })
})
