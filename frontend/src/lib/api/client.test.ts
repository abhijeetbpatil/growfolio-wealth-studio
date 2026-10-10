import { ApiError } from './client'

describe('ApiError', () => {
  it('reads the backend error envelope', () => {
    const err = new ApiError(409, {
      error: { code: 'email_taken', message: 'Email already registered', request_id: 'r-1' },
    })
    expect(err.message).toBe('Email already registered')
    expect(err.code).toBe('email_taken')
    expect(err.requestId).toBe('r-1')
  })

  it('falls back when the body is not an envelope', () => {
    const err = new ApiError(502, null)
    expect(err.code).toBe('unknown_error')
    expect(err.message).toBe('Request failed (502)')
  })

  it('maps validation details to fields, first message wins', () => {
    const err = new ApiError(422, {
      error: {
        code: 'validation_error',
        message: 'Invalid request',
        details: [
          { loc: ['body', 'email'], msg: 'Value error, not an email' },
          { loc: ['body', 'email'], msg: 'second' },
          { loc: ['body', 'items', 0], msg: 'ignored: numeric leaf' },
        ],
      },
    })
    expect(err.fieldErrors()).toEqual({ email: 'not an email' })
  })
})
