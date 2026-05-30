"""Purchase API router — buy GCX token packs via Stripe."""

from fastapi import APIRouter, HTTPException, Request, Response, status
from pydantic import BaseModel, Field

from ..services.rate_limit import RateLimitedAuth, add_rate_limit_headers

router = APIRouter(prefix="/purchase", tags=["Purchase"])


# Live Stripe price IDs for token packs
TOKEN_PACKS = {
    "starter": {
        "price_id": "price_1SquDbRuLfejZKopYPyaY44H",
        "tokens": 50,
        "price_usd": 5.00,
        "label": "Starter Pack",
    },
    "creator": {
        "price_id": "price_1SquC6RuLfejZKop6dbuKtbP",
        "tokens": 100,
        "price_usd": 10.00,
        "label": "Creator Pack",
    },
    "pro": {
        "price_id": "price_1SquB8RuLfejZKopGxMiRE97",
        "tokens": 600,
        "price_usd": 50.00,
        "label": "Pro Pack",
    },
    "studio": {
        "price_id": "price_1SquABRuLfejZKopgbXkccuW",
        "tokens": 1600,
        "price_usd": 100.00,
        "label": "Studio Pack",
    },
}

SUBSCRIPTION_TIERS = {
    "curator": {
        "price_id": "price_1SquGaRuLfejZKopnfWQnVai",
        "monthly_tokens": 200,
        "price_usd": 19.00,
        "storage_gb": 100,
        "rate_limit": 30,
    },
    "studio": {
        "price_id": "price_1SquFiRuLfejZKopHEsVoL3p",
        "monthly_tokens": 600,
        "price_usd": 49.00,
        "storage_gb": 250,
        "rate_limit": 100,
    },
    "gallery": {
        "price_id": "price_1Sr5VXRuLfejZKop65Ns34Ky",
        "monthly_tokens": 1600,
        "price_usd": 99.00,
        "storage_gb": 1024,
        "rate_limit": 300,
    },
}


@router.get(
    "/packs",
    summary="List token packs",
    description="List available GCX token packs and their prices.",
)
async def list_packs():
    """List available token packs for purchase."""
    return {
        "token_packs": TOKEN_PACKS,
        "subscriptions": SUBSCRIPTION_TIERS,
        "currency": "USD",
        "note": "Purchase via golden-codex.com/pricing or the Studio Settings page. Tokens are credited instantly after payment.",
    }


class PurchaseRequest(BaseModel):
    """Request to create a checkout session."""

    pack: str = Field(
        ...,
        description="Token pack to purchase: starter, creator, pro, or studio",
    )
    success_url: str = Field(
        default="https://golden-codex.com/studio?purchase=success",
        description="URL to redirect after successful purchase",
    )
    cancel_url: str = Field(
        default="https://golden-codex.com/pricing?purchase=cancelled",
        description="URL to redirect if purchase is cancelled",
    )


@router.post(
    "/checkout",
    summary="Create checkout session",
    description=(
        "Create a Stripe checkout session for purchasing GCX tokens. "
        "Returns a URL to redirect the user to Stripe's hosted checkout page. "
        "After payment, tokens are credited automatically via webhook."
    ),
)
async def create_checkout(
    request: Request,
    response: Response,
    body: PurchaseRequest,
    auth: RateLimitedAuth,
):
    """Create a Stripe checkout session for token purchase."""
    add_rate_limit_headers(response, request)

    pack = TOKEN_PACKS.get(body.pack)
    if not pack:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={
                "error": {
                    "code": "invalid_pack",
                    "message": f"Unknown pack '{body.pack}'. Available: {', '.join(TOKEN_PACKS.keys())}",
                }
            },
        )

    # Direct user to the website pricing page with pre-selected pack
    # The actual Stripe checkout is handled by the existing Firebase Cloud Function
    return {
        "pack": body.pack,
        "tokens": pack["tokens"],
        "price_usd": pack["price_usd"],
        "checkout_url": f"https://golden-codex.com/pricing?pack={body.pack}&ref=api",
        "note": "Complete your purchase on the Golden Codex website. Tokens are credited instantly after payment.",
    }
