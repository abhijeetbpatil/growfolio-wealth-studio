import { Link } from '@tanstack/react-router'

import { LegalDocument } from '../components/LegalDocument'

export function TermsPage() {
  return (
    <LegalDocument title="Terms of use">
      <section>
        <h2>What Growfolio is</h2>
        <p>
          Growfolio is a planning tool. It shows the maths for the numbers you enter and shares
          research notes. It is not a registered investment adviser, and nothing in it is advice for
          your personal situation. Past returns don’t promise future ones.
        </p>
      </section>

      <section>
        <h2>Your account</h2>
        <ul>
          <li>
            Keep your password to yourself. You’re responsible for what happens in your account.
          </li>
          <li>Enter figures that are yours. Results are only as accurate as what goes in.</li>
          <li>Don’t try to reach other people’s data or disrupt the service.</li>
        </ul>
      </section>

      <section>
        <h2>Smart Picks and the wallet</h2>
        <p>
          Smart Picks are research notes you pay for once. They are information, not a
          recommendation to buy or sell anything. You keep access after a pick stops being sold.
        </p>
        <p>
          Your wallet balance is added by a Growfolio admin and can only be spent on Smart Picks. It
          isn’t a bank account and doesn’t earn interest. Each wallet entry is recorded and can’t be
          edited afterwards.
        </p>
      </section>

      <section>
        <h2>Ask Growfolio</h2>
        <p>AI answers can be wrong or incomplete. Check anything important before you act on it.</p>
      </section>

      <section>
        <h2>Changes</h2>
        <p>
          We’ll update the date at the top when these terms change. How we handle your data is
          described in the{' '}
          <Link to="/privacy" className="font-medium text-primary underline underline-offset-4">
            privacy notice
          </Link>
          .
        </p>
      </section>
    </LegalDocument>
  )
}
