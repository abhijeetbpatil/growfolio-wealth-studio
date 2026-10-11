"""Phase 12: the help bot (C8), calculator routing and pick Q&A (C2), and FAQ suggestions (C7). The model
is mocked through LiteLLM (ai_on)."""

import uuid
from decimal import Decimal

from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import AIUsage, AuditLog, Faq, HelpQuestion, User, Wallet
from app.platform.rbac import Role
from tests.helpers import auth, fund, login
from tests.integration.ai.conftest import Mock
from tests.integration.marketplace.shop import buy, make_rec, make_type
from tests.integration.marketplace.shop import fund as top_up

API = "/api/v1"
WALLET_FAQ = (
    "How do I add money to my wallet?",
    "Open Wallet and choose Add money: ₹100 to ₹50,000 at a time.",
)


async def _member(client: AsyncClient, session: AsyncSession, make_user, email: str) -> tuple[User, dict]:  # type: ignore[no-untyped-def]
    user = await make_user(email)
    await fund(session, user, 10)
    return user, auth(await login(client, email))


async def _balance(session: AsyncSession, user: User) -> Decimal:
    return Decimal(await session.scalar(select(Wallet.balance).where(Wallet.user_id == user.id)) or 0)


async def _open_questions(session: AsyncSession) -> list[str]:
    return list(
        await session.scalars(select(HelpQuestion.question).where(HelpQuestion.resolved_at.is_(None)))
    )


# ---- Help bot ---------------------------------------------------------------------------------


async def test_help_needs_ai_and_runs_no_model_when_nothing_matches(
    client: AsyncClient,
    session: AsyncSession,
    make_user,  # type: ignore[no-untyped-def]
    ai_on: Mock,
) -> None:
    user, h = await _member(client, session, make_user, "help@example.com")
    ai_on("this reply must not be used")
    r = await client.post(
        f"{API}/ai/help", headers=h, json={"question": "Can I pay rent here? I'm 9876543210"}
    )
    assert r.status_code == 200, r.text
    out = r.json()
    assert (out["answered"], out["usage_id"], out["sources"], Decimal(out["charged_inr"])) == (
        False,
        None,
        [],
        0,
    )
    assert await session.scalar(select(AIUsage)) is None
    # Kept for the admins, scrubbed and with no link to who asked.
    assert await _open_questions(session) == ["Can I pay rent here? I'm [phone]"]
    log = await session.scalar(select(AuditLog).where(AuditLog.action == "ai.help.answered"))
    assert log is not None and log.data["searched_only"] is True and log.actor_id == user.id


async def test_help_answers_from_a_cited_page_for_free(
    client: AsyncClient,
    session: AsyncSession,
    make_user,  # type: ignore[no-untyped-def]
    ai_on: Mock,
) -> None:
    user, h = await _member(client, session, make_user, "help@example.com")
    faq = Faq(id=uuid.uuid4(), tenant_id=user.tenant_id, question=WALLET_FAQ[0], answer=WALLET_FAQ[1])
    session.add(faq)
    await session.flush()
    before = await _balance(session, user)

    ai_on({"answered": True, "answer": "Choose Add money; ₹100 to ₹75,000 at a time.", "sources": [1, 1, 9]})
    r = await client.post(f"{API}/ai/help", headers=h, json={"question": "How do I add money?"})
    out = r.json()
    assert out["answered"] is True
    assert [s["id"] for s in out["sources"]] == [str(faq.id)]
    assert out["unverified"] == ["75,000"]
    assert Decimal(out["charged_inr"]) == 0 and await _balance(session, user) == before
    assert await session.get(AIUsage, uuid.UUID(out["usage_id"])) is not None
    assert await _open_questions(session) == []

    # An answer that cites nothing counts as not answered, and the question is kept.
    ai_on({"answered": True, "answer": "Open Wallet.", "sources": []})
    out = (await client.post(f"{API}/ai/help", headers=h, json={"question": "Add money how?"})).json()
    assert (out["answered"], out["answer"], out["sources"]) == (False, None, [])
    assert await _open_questions(session) == ["Add money how?"]


# ---- Calculator routing -----------------------------------------------------------------------


async def test_routing_picks_a_calculator_with_only_stated_values(
    client: AsyncClient,
    session: AsyncSession,
    make_user,  # type: ignore[no-untyped-def]
    ai_on: Mock,
) -> None:
    _, h = await _member(client, session, make_user, "route@example.com")
    ai_on(
        {
            "key": "emi",
            "reason": "Works out the monthly payment.",
            "inputs": {"loan_amount": 6400000, "annual_rate_pct": 8.5},
            "alternatives": ["emi", "rent-vs-buy"],
            "clarify": "ignored when a calculator is chosen",
        }
    )
    r = await client.post(f"{API}/ai/calculators/route", headers=h, json={"question": "EMI on a ₹64L loan?"})
    assert r.status_code == 200, r.text
    out = r.json()
    assert out["calculator"]["key"] == "emi"
    assert out["inputs"] == {"loan_amount": "6400000"}
    assert len(out["dropped"]) == 1 and "8.5" in out["dropped"][0]
    assert [a["key"] for a in out["alternatives"]] == ["rent-vs-buy"]
    assert out["clarify"] is None
    assert Decimal(out["charged_inr"]) == Decimal("1.00")
    log = await session.scalar(select(AuditLog).where(AuditLog.action == "ai.calculators.routed"))
    assert log is not None and log.data == {"key": "emi", "filled": 1, "dropped": 1}

    ai_on({"key": "made-up", "reason": "x", "inputs": {"a": 1}, "alternatives": [], "clarify": None})
    out = (await client.post(f"{API}/ai/calculators/route", headers=h, json={"question": "Crypto?"})).json()
    assert (out["calculator"], out["inputs"], out["reason"]) == (None, {}, "")
    assert out["clarify"]


# ---- FAQ suggestions --------------------------------------------------------------------------


async def test_faq_suggestions_come_from_real_questions_and_are_scrubbed(
    client: AsyncClient,
    session: AsyncSession,
    make_user,  # type: ignore[no-untyped-def]
    ai_on: Mock,
) -> None:
    admin = await make_user("ta@example.com", Role.TENANT_ADMIN)
    await make_user("m@example.com")
    ta = auth(await login(client, "ta@example.com"))
    member = auth(await login(client, "m@example.com"))
    await fund(session, admin, 50)
    ai_on({"suggestions": []})

    url = f"{API}/admin/ai/faq-suggestions"
    assert (await client.post(url, headers=member)).status_code == 403
    r = await client.post(url, headers=ta)
    assert (r.status_code, r.json()["error"]["code"]) == (409, "nothing_to_suggest")

    qs = [
        HelpQuestion(id=uuid.uuid4(), tenant_id=admin.tenant_id, question=f"Tax report {i}?")
        for i in range(2)
    ]
    session.add_all(qs)
    await session.flush()
    ai_on(
        {
            "suggestions": [
                {
                    "question": "Invented",
                    "answer": "Nobody asked.",
                    "category": None,
                    "asked": [5],
                    "claims_to_verify": [],
                },
                {
                    "question": "Can I download my tax report?",
                    "answer": "Mail help@growfolio.example for guaranteed returns.",
                    "category": "Tax",
                    "asked": [1, 2, 2],
                    "claims_to_verify": ["There is a PDF download."],
                },
            ]
        }
    )
    r = await client.post(url, headers=ta)
    assert r.status_code == 200, r.text
    [s] = r.json()["suggestions"]
    assert s["answer"] == "Mail [email] for guaranteed returns."
    assert sorted(s["question_ids"]) == sorted(str(q.id) for q in qs)
    assert [f["code"] for f in s["findings"]] == ["language_promise"]
    log = await session.scalar(select(AuditLog).where(AuditLog.action == "ai.faqs.suggested"))
    assert log is not None and log.data["dropped"] == 1 and log.data["questions"] == 2
    # Nothing is saved: the questions stay open until an FAQ resolves them.
    assert len(await _open_questions(session)) == 2


# ---- Pick Q&A ---------------------------------------------------------------------------------


async def test_only_a_buyer_can_ask_about_a_pick_and_it_cannot_be_explained(
    client: AsyncClient,
    session: AsyncSession,
    make_user,  # type: ignore[no-untyped-def]
    ai_on: Mock,
) -> None:
    await make_user("ta@example.com", Role.TENANT_ADMIN)
    ta = auth(await login(client, "ta@example.com"))
    rec = await make_rec(
        client, ta, await make_type(client, ta), research_notes="Notes for ravi@example.com."
    )
    buyer, me = await _member(client, session, make_user, "buyer@example.com")
    _, other = await _member(client, session, make_user, "other@example.com")
    await top_up(client, ta, buyer.id, "1000")
    await client.put(f"{API}/marketplace/cart/{rec}", headers=me)
    assert (await buy(client, me)).status_code == 201

    ai_on({"answer": "The notes cover tracking error only.", "follow_ups": []})
    body = {"message": "What do the notes say?", "context": {"kind": "pick", "id": rec}}
    r = await client.post(f"{API}/ai/copilot", headers=other, json=body)
    assert r.status_code == 404
    r = await client.post(f"{API}/ai/copilot", headers=me, json=body)
    assert r.status_code == 200, r.text
    bad = {"message": "Hi there", "context": {"kind": "pick", "id": "not-a-uuid"}}
    assert (await client.post(f"{API}/ai/copilot", headers=me, json=bad)).status_code == 404
    no_id = {"message": "Hi there", "context": {"kind": "pick"}}
    assert (await client.post(f"{API}/ai/copilot", headers=me, json=no_id)).status_code == 422

    r = await client.post(f"{API}/ai/explain", headers=me, json={"kind": "pick", "id": rec})
    assert r.status_code == 400
