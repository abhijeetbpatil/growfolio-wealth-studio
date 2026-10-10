import { LegalDocument } from '../components/LegalDocument'

export function PrivacyPage() {
  return (
    <LegalDocument title="Privacy notice">
      <section>
        <h2>What we keep</h2>
        <ul>
          <li>Your account: name, email address and a scrambled (hashed) form of your password.</li>
          <li>
            Profile details you choose to add, such as your city, income, expenses and attitude to
            risk.
          </li>
          <li>
            The figures you enter: assets, loans, goals, insurance, tax details and saved calculator
            plans.
          </li>
          <li>Your wallet entries and the Smart Picks you buy.</li>
          <li>
            A security log of sign-ins and account changes, with the IP address they came from.
          </li>
        </ul>
      </section>

      <section>
        <h2>Who can see it</h2>
        <p>
          Your financial figures are visible only to you. Admins of your Growfolio organisation can
          see your name, email, wallet and purchases so they can run the service, but not your net
          worth, goals or tax plans.
        </p>
        <p>We don’t sell your data or show you third-party adverts.</p>
      </section>

      <section>
        <h2>Ask Growfolio and AI</h2>
        <p>
          When you use Ask Growfolio or dashboard insights, your question and the figures needed to
          answer it are sent to our AI provider. Calculations are done by Growfolio, not by the AI.
          We keep your conversations until you delete them.
        </p>
      </section>

      <section>
        <h2>Cookies</h2>
        <p>
          We use one cookie, to keep you signed in. There are no tracking or advertising cookies.
        </p>
      </section>

      <section>
        <h2>Your choices</h2>
        <p>
          You can correct your profile at any time, and delete figures, plans and conversations
          yourself. To get a copy of your data or close your account, ask your Growfolio admin.
        </p>
      </section>
    </LegalDocument>
  )
}
