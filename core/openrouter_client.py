import httpx
import time
import logging
import json

logger = logging.getLogger(__name__)


class OpenRouterError(Exception):
    """Custom exception for OpenRouter API errors."""
    pass


class OpenRouterClient:
    def __init__(self, api_key: str):
        self.api_key = api_key
        # Use longer timeout for image generation (flux models can take 30-60 seconds)
        self.client = httpx.Client(timeout=120.0)
        if not api_key:
            logger.warning("OpenRouter API key is not set")

    def chat_completion(self, messages: list[dict], model: str) -> str:
        """Make a chat completion request to OpenRouter API."""
        url = "https://openrouter.ai/api/v1/chat/completions"
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }
        payload = {
            "model": model,
            "messages": messages,
        }
        max_retries = 3
        retryable_statuses = {429, 500, 502, 503}
        
        logger.debug(f"Making chat completion request to {model}")
        
        for attempt in range(max_retries):
            try:
                response = self.client.post(url, headers=headers, json=payload)
                if response.status_code == 200:
                    logger.debug(f"Chat completion successful (attempt {attempt + 1})")
                    return response.json()["choices"][0]["message"]["content"]
                elif response.status_code in retryable_statuses and attempt < max_retries - 1:
                    wait_time = 2 ** attempt
                    logger.warning(f"API returned {response.status_code}, retrying in {wait_time}s (attempt {attempt + 1}/{max_retries})")
                    time.sleep(wait_time)
                    continue
                else:
                    error_msg = f"API error {response.status_code}: {response.text}"
                    logger.error(error_msg)
                    raise OpenRouterError(error_msg)
            except httpx.RequestError as e:
                if attempt < max_retries - 1:
                    wait_time = 2 ** attempt
                    logger.warning(f"Request error: {e}, retrying in {wait_time}s (attempt {attempt + 1}/{max_retries})")
                    time.sleep(wait_time)
                    continue
                else:
                    error_msg = f"Request error after {max_retries} attempts: {e}"
                    logger.error(error_msg)
                    raise OpenRouterError(error_msg)

    def generate_image(self, prompt: str, model: str, size: str = "1024x1024") -> bytes:
        """Generate an image using OpenRouter API.
        
        Supports both DALL-E style (images/generations endpoint) and 
        Flux style (chat/completions endpoint with modalities).
        """
        # Check if model is a flux model (uses chat completions endpoint)
        is_flux_model = "flux" in model.lower() or "black-forest" in model.lower()
        
        if is_flux_model:
            # Use chat completions endpoint for flux models
            url = "https://openrouter.ai/api/v1/chat/completions"
            headers = {
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json",
            }
            payload = {
                "model": model,
                "messages": [
                    {
                        "role": "user",
                        "content": prompt
                    }
                ],
                "modalities": ["image", "text"],
                "stream": False
            }
        else:
            # Use images/generations endpoint for DALL-E and similar models
            url = "https://openrouter.ai/api/v1/images/generations"
            headers = {
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json",
            }
            payload = {
                "model": model,
                "prompt": prompt,
                "size": size,
            }
        
        max_retries = 3
        retryable_statuses = {429, 500, 502, 503}
        
        logger.debug(f"Generating image with {model}, size: {size}, endpoint: {'chat/completions' if is_flux_model else 'images/generations'}")
        
        # Retry logic for image generation request
        response = None
        for attempt in range(max_retries):
            try:
                response = self.client.post(url, headers=headers, json=payload)
                if response.status_code == 200:
                    # Check if response has content
                    if not response.text and not response.content:
                        if attempt < max_retries - 1:
                            wait_time = 2 ** attempt
                            logger.warning(f"Empty response received, retrying in {wait_time}s (attempt {attempt + 1}/{max_retries})")
                            time.sleep(wait_time)
                            continue
                        else:
                            error_msg = "API returned empty response after all retries"
                            logger.error(error_msg)
                            raise OpenRouterError(error_msg)
                    
                    # Parse JSON to check for errors
                    try:
                        response_json = response.json()
                        # Check if response contains an error (even with 200 status)
                        if "error" in response_json:
                            error_info = response_json.get("error", {})
                            error_message = error_info.get('message', 'Unknown error')
                            error_type = error_info.get('type', 'unknown')
                            
                            # Retry on provider errors (might be temporary)
                            if ("provider" in error_message.lower() or error_type in ["provider_error", "rate_limit"]) and attempt < max_retries - 1:
                                wait_time = 2 ** attempt
                                logger.warning(f"Provider error detected: {error_message}, retrying in {wait_time}s (attempt {attempt + 1}/{max_retries})")
                                time.sleep(wait_time)
                                continue
                            
                            error_msg = f"API error: {error_message} (type: {error_type})"
                            logger.error(error_msg)
                            logger.error(f"Full error response: {json.dumps(response_json, indent=2)[:1000]}")
                            raise OpenRouterError(error_msg)
                    except ValueError:
                        # Not JSON, continue with normal processing
                        pass
                    
                    logger.debug(f"Image generation request successful (attempt {attempt + 1})")
                    break
                elif response.status_code in retryable_statuses and attempt < max_retries - 1:
                    wait_time = 2 ** attempt
                    logger.warning(f"API returned {response.status_code}, retrying in {wait_time}s (attempt {attempt + 1}/{max_retries})")
                    time.sleep(wait_time)
                    continue
                else:
                    response_text = response.text if hasattr(response, 'text') and response.text else 'No response text'
                    error_msg = f"API error {response.status_code}: {response_text[:500]}"
                    logger.error(error_msg)
                    raise OpenRouterError(error_msg)
            except httpx.RequestError as e:
                if attempt < max_retries - 1:
                    wait_time = 2 ** attempt
                    logger.warning(f"Request error: {e}, retrying in {wait_time}s (attempt {attempt + 1}/{max_retries})")
                    time.sleep(wait_time)
                    continue
                else:
                    error_msg = f"Request error after {max_retries} attempts: {e}"
                    logger.error(error_msg)
                    raise OpenRouterError(error_msg)
        
        # Parse response based on model type
        try:
            # Check if response is valid before parsing
            if response.status_code != 200:
                error_msg = f"API returned status {response.status_code}: {response.text[:500]}"
                logger.error(error_msg)
                raise OpenRouterError(error_msg)
            
            # Try to parse JSON
            try:
                response_json = response.json()
            except ValueError as e:
                error_msg = f"Failed to parse JSON response: {e}. Response text: {response.text[:1000]}"
                logger.error(error_msg)
                raise OpenRouterError(error_msg)
            
            if is_flux_model:
                # Flux models return images in choices[0].message.images or different structure
                logger.debug(f"Flux model response keys: {list(response_json.keys())}")
                if "choices" in response_json and len(response_json["choices"]) > 0:
                    choice = response_json["choices"][0]
                    logger.debug(f"Choice keys: {list(choice.keys())}")
                    message = choice.get("message", {})
                    logger.debug(f"Message keys: {list(message.keys())}")
                    
                    # Check for images in message
                    if "images" in message and len(message["images"]) > 0:
                        image_item = message["images"][0]
                        # Check for image_url.url (data URL format)
                        if "image_url" in image_item and "url" in image_item["image_url"]:
                            image_url = image_item["image_url"]["url"]
                            # Check if it's a data URL (base64 encoded)
                            if image_url.startswith("data:image"):
                                import base64
                                import re
                                # Extract base64 data from data URL
                                match = re.search(r'base64,(.+)', image_url)
                                if match:
                                    image_data = match.group(1)
                                    logger.debug("Extracted base64 image data from data URL")
                                    return base64.b64decode(image_data)
                            logger.debug(f"Image URL received from flux model: {image_url[:100]}...")
                        # Fallback to direct url field
                        elif "url" in image_item:
                            image_url = image_item["url"]
                            if image_url.startswith("data:image"):
                                import base64
                                import re
                                match = re.search(r'base64,(.+)', image_url)
                                if match:
                                    image_data = match.group(1)
                                    logger.debug("Extracted base64 image data from data URL")
                                    return base64.b64decode(image_data)
                            logger.debug(f"Image URL received from flux model: {image_url[:100]}...")
                        # Try base64 data if URL not available
                        elif "data" in image_item:
                            import base64
                            image_data = image_item["data"]
                            logger.debug("Extracted base64 image data directly")
                            return base64.b64decode(image_data)
                    # Check for content with image data
                    elif "content" in message:
                        content = message["content"]
                        if isinstance(content, list):
                            for item in content:
                                if item.get("type") == "image" and "image_url" in item:
                                    image_url = item["image_url"].get("url")
                                    if image_url:
                                        logger.debug(f"Image URL from content: {image_url}")
                                        break
                        elif isinstance(content, str) and content.startswith("http"):
                            image_url = content
                            logger.debug(f"Image URL from string content: {image_url}")
                    else:
                        # Log full response for debugging
                        logger.error(f"No images found in flux response. Response JSON: {json.dumps(response_json, indent=2)[:2000]}")
                        raise OpenRouterError(f"No images in flux model response. Response structure: {list(response_json.keys())}")
                else:
                    # Log the actual response for debugging
                    response_text = response.text if hasattr(response, 'text') and response.text else str(response.content[:1000] if hasattr(response, 'content') else 'No response content')
                    logger.error(f"Invalid flux model response structure. Response status: {response.status_code}")
                    logger.error(f"Response text (first 2000 chars): {response_text[:2000]}")
                    logger.error(f"Response JSON keys: {list(response_json.keys()) if response_json else 'None'}")
                    if response_json:
                        logger.error(f"Full response JSON: {json.dumps(response_json, indent=2)[:3000]}")
                    raise OpenRouterError(f"Invalid flux model response structure. Status: {response.status_code}, Keys: {list(response_json.keys()) if response_json else 'None'}")
            else:
                # DALL-E style returns data[0].url
                image_url = response_json["data"][0]["url"]
                logger.debug(f"Image URL received: {image_url}")
        except (KeyError, IndexError, ValueError) as e:
            error_msg = f"Failed to parse image URL from response: {e}. Response: {json.dumps(response_json, indent=2)[:2000] if 'response_json' in locals() else response.text[:500]}"
            logger.error(error_msg)
            raise OpenRouterError(error_msg)
        
        # If we have image data directly (base64), return it
        if not image_url:
            logger.error(f"No image URL found. Response structure: {json.dumps(response_json, indent=2)[:2000]}")
            raise OpenRouterError("No image URL or data found in response")
        
        # Retry logic for image fetch request
        for attempt in range(max_retries):
            try:
                image_response = self.client.get(image_url)
                if image_response.status_code == 200:
                    logger.debug(f"Image fetched successfully (attempt {attempt + 1})")
                    return image_response.content
                elif image_response.status_code in retryable_statuses and attempt < max_retries - 1:
                    wait_time = 2 ** attempt
                    logger.warning(f"Image fetch returned {image_response.status_code}, retrying in {wait_time}s (attempt {attempt + 1}/{max_retries})")
                    time.sleep(wait_time)
                    continue
                else:
                    error_msg = f"Image fetch error {image_response.status_code}: {image_response.text}"
                    logger.error(error_msg)
                    raise OpenRouterError(error_msg)
            except httpx.RequestError as e:
                if attempt < max_retries - 1:
                    wait_time = 2 ** attempt
                    logger.warning(f"Image fetch request error: {e}, retrying in {wait_time}s (attempt {attempt + 1}/{max_retries})")
                    time.sleep(wait_time)
                    continue
                else:
                    error_msg = f"Image fetch error after {max_retries} attempts: {e}"
                    logger.error(error_msg)
                    raise OpenRouterError(error_msg)
