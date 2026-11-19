"""AWS Bedrock (Claude and other models hosted in your AWS account).

Credentials are never passed explicitly: boto3 finds them itself, from an IAM role when
running on AWS, or from the AWS_ACCESS_KEY_ID / AWS_SECRET_ACCESS_KEY environment variables
for local development. The model must be enabled for your account in the Bedrock console.
"""

from app.core.config import settings
from app.llm.base import LLMConfigError, LLMSpec, import_sdk, register


@register("bedrock")
def build_bedrock(spec: LLMSpec):
    model_id = (spec.model or settings.bedrock_model_id or "").strip()
    if not model_id:
        raise LLMConfigError(
            "The Bedrock provider needs BEDROCK_MODEL_ID: a model or inference profile ID "
            "that is enabled in your AWS account."
        )
    sdk = import_sdk("langchain_aws", "langchain-aws")
    return sdk.ChatBedrockConverse(
        model=model_id,
        region_name=settings.bedrock_region or settings.aws_region,
        temperature=spec.temperature,
        max_tokens=spec.max_tokens,
    )
