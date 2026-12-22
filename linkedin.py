
import os
import json
import base64
import logging
import httpx

from datetime import datetime, timezone, timedelta
from dotenv import load_dotenv


# Project configuration
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
ENV_FILE = os.path.join(BASE_DIR, ".env")

load_dotenv(dotenv_path=ENV_FILE)

BUFFER_URL = "https://api.buffer.com"
UPLOAD_URL = "https://uploads.buffer.com/uploads"

IST = timezone(timedelta(hours=5, minutes=30))

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def get_buffer_config():
    """Read Buffer credentials."""

    load_dotenv(dotenv_path=ENV_FILE)

    api_key = os.getenv("BUFFER_API_KEY")
    channel_id = os.getenv("BUFFER_CHANNEL_ID")
    organization_id = os.getenv("BUFFER_ORGANIZATION_ID")

    missing = []

    if not api_key:
        missing.append("BUFFER_API_KEY")

    if not channel_id:
        missing.append("BUFFER_CHANNEL_ID")

    if not organization_id:
        missing.append("BUFFER_ORGANIZATION_ID")

    if missing:
        return None, None, None, (
            "Missing configuration: " + ", ".join(missing)
        )

    return api_key, channel_id, organization_id, None


def upload_buffer_image(
    image_bytes,
    mime_type="image/jpeg",
    filename=None
):
    api_key, _, organization_id, error = get_buffer_config()

    if error:
        return {"success": False, "message": error}

    if not image_bytes:
        return {
            "success": False,
            "message": "Image data empty hai."
        }

    extensions = {
        "image/jpeg": "jpg",
        "image/png": "png",
        "image/webp": "webp",
        "image/gif": "gif"
    }

    extension = extensions.get(mime_type)

    if not extension:
        return {
            "success": False,
            "message": f"Unsupported image format: {mime_type}"
        }

    if not filename:
        filename = f"post-image.{extension}"

    try:
        encoded_filename = base64.b64encode(
            filename.encode("utf-8")
        ).decode("ascii")

        encoded_org = base64.b64encode(
            organization_id.encode("utf-8")
        ).decode("ascii")

        headers = {
            "Authorization": f"Bearer {api_key}",
            "Tus-Resumable": "1.0.0",
            "Content-Type": "application/offset+octet-stream",
            "Upload-Length": str(len(image_bytes)),
            "Upload-Metadata": (
                f"filename {encoded_filename},"
                f"organizationId {encoded_org}"
            )
        }

        logger.info("Uploading image to Buffer...")

        response = httpx.post(
            UPLOAD_URL,
            headers=headers,
            content=image_bytes,
            timeout=60
        )

        response.raise_for_status()

        asset = response.json()

        if asset.get("status") != "ready":
            return {
                "success": False,
                "message": (
                    "Buffer image ready nahi hui. "
                    f"Response: {asset}"
                )
            }

        asset_id = asset.get("id")

        if not asset_id:
            return {
                "success": False,
                "message": "Buffer image asset ID nahi mili."
            }

        logger.info("Image uploaded successfully.")

        return {
            "success": True,
            "asset_id": asset_id,
            "message": "Image successfully Buffer par upload ho gayi."
        }

    except httpx.HTTPStatusError as e:
        logger.error("Buffer upload error: %s", e.response.text)

        return {
            "success": False,
            "message": (
                f"Buffer upload failed: HTTP "
                f"{e.response.status_code} - {e.response.text}"
            )
        }

    except Exception as e:
        logger.exception("Image upload error")

        return {
            "success": False,
            "message": f"Image upload error: {e}"
        }


def send_buffer_request(query):

    api_key, _, _, error = get_buffer_config()

    if error:
        return {
            "success": False,
            "message": error
        }

    try:
        response = httpx.post(
            BUFFER_URL,
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json"
            },
            json={"query": query},
            timeout=30
        )

        response.raise_for_status()

        result = response.json()

        if result.get("errors"):
            return {
                "success": False,
                "message": str(result["errors"])
            }

        data = result.get("data", {}).get("createPost", {})
        post = data.get("post")

        if post:
            return {
                "success": True,
                "post_id": post.get("id"),
                "message": "Post successfully Buffer mein save ho gayi."
            }

        return {
            "success": False,
            "message": data.get(
                "message",
                "Buffer ne post create nahi ki. Response: " + str(data)
            )
        }

    except httpx.HTTPStatusError as e:
        logger.error("Buffer API error: %s", e.response.text)

        return {
            "success": False,
            "message": (
                f"Buffer API error: HTTP "
                f"{e.response.status_code} - {e.response.text}"
            )
        }

    except Exception as e:
        logger.exception("Buffer API request error")

        return {
            "success": False,
            "message": str(e)
        }


def prepare_image_asset(
    image_bytes,
    mime_type="image/jpeg",
    filename=None
):

    if not image_bytes:
        return {
            "success": True,
            "asset_id": None
        }

    return upload_buffer_image(
        image_bytes,
        mime_type,
        filename
    )


def create_post_query(
    post_text,
    channel_id,
    mode,
    due_at=None,
    asset_id=None
):

    assets_part = ""

    if asset_id:
        assets_part = f"""
            assets: [
                {{
                    image: {{
                        id: {json.dumps(asset_id)}
                    }}
                }}
            ]
        """

    due_at_part = ""

    if due_at:
        due_at_part = f"""
            dueAt: {json.dumps(due_at)}
        """

    query = f"""
    mutation CreatePost {{
        createPost(input: {{
            text: {json.dumps(post_text)}
            channelId: {json.dumps(channel_id)}
            schedulingType: automatic
            mode: {mode}
            saveToDraft: {str(mode == "addToQueue").lower()}
            {due_at_part}
            {assets_part}
        }}) {{
            ... on PostActionSuccess {{
                post {{
                    id
                    text
                    dueAt
                }}
            }}
            ... on MutationError {{
                message
            }}
        }}
    }}
    """

    return query


def create_linkedin_draft(
    post_text,
    image_bytes=None,
    mime_type="image/jpeg",
    filename=None
):

    _, channel_id, _, error = get_buffer_config()

    if error:
        return {
            "success": False,
            "message": error
        }

    image_result = prepare_image_asset(
        image_bytes,
        mime_type,
        filename
    )

    if not image_result.get("success"):
        return image_result

    query = create_post_query(
        post_text=post_text,
        channel_id=channel_id,
        mode="addToQueue",
        asset_id=image_result.get("asset_id")
    )

    return send_buffer_request(query)


def create_linkedin_scheduled_post(
    post_text,
    scheduled_at,
    image_bytes=None,
    mime_type="image/jpeg",
    filename=None
):

    try:
        _, channel_id, _, error = get_buffer_config()

        if error:
            return {
                "success": False,
                "message": error
            }

        local_time = datetime.strptime(
            scheduled_at,
            "%Y-%m-%d %H:%M"
        )

        india_time = local_time.replace(tzinfo=IST)

        if india_time <= datetime.now(IST):
            return {
                "success": False,
                "message": "Scheduling time future mein hona chahiye."
            }

        utc_time = india_time.astimezone(timezone.utc)

        due_at = utc_time.isoformat(
            timespec="milliseconds"
        ).replace("+00:00", "Z")

        image_result = prepare_image_asset(
            image_bytes,
            mime_type,
            filename
        )

        if not image_result.get("success"):
            return image_result

        query = create_post_query(
            post_text=post_text,
            channel_id=channel_id,
            mode="customScheduled",
            due_at=due_at,
            asset_id=image_result.get("asset_id")
        )

        result = send_buffer_request(query)

        if result.get("success"):
            result["message"] = (
                "LinkedIn post successfully schedule ho gayi."
            )
            result["scheduled_at"] = scheduled_at

        return result

    except ValueError:
        return {
            "success": False,
            "message": (
                "Date format galat hai. "
                "YYYY-MM-DD HH:MM use karo."
            )
        }

    except Exception as e:
        logger.exception("Scheduling error")

        return {
            "success": False,
            "message": str(e)
        }


def create_linkedin_publish_now(
    post_text,
    image_bytes=None,
    mime_type="image/jpeg",
    filename=None
):
    """Submit a LinkedIn post to Buffer for immediate publishing."""

    try:
        _, channel_id, _, error = get_buffer_config()

        if error:
            return {
                "success": False,
                "message": error
            }

        image_result = prepare_image_asset(
            image_bytes,
            mime_type,
            filename
        )

        if not image_result.get("success"):
            return image_result

        query = create_post_query(
            post_text=post_text,
            channel_id=channel_id,
            mode="shareNow",
            asset_id=image_result.get("asset_id")
        )

        result = send_buffer_request(query)

        if result.get("success"):
            result["message"] = (
                "Buffer ne post ko immediate publishing ke liye "
                "accept kar liya hai. LinkedIn par status check karo."
            )

        return result

    except Exception as e:
        logger.exception("Immediate publishing error")

        return {
            "success": False,
            "message": str(e)
        }
