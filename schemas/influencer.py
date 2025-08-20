class InfluencerSchema:
    """Validation schema for influencer registration."""

    required_fields = ['name', 'phone', 'email', 'instagram_url', 'screenshot']

    @classmethod
    def validate(cls, data):
        """
        Validate influencer registration payload.
        :param data: dict
        :return: (is_valid: bool, errors: dict)
        """
        errors = {}

        # Required fields
        for field in cls.required_fields:
            if not data.get(field):
                errors[field] = f"{field} is required"

        # Email format
        if data.get("email") and "@" not in data["email"]:
            errors["email"] = "Invalid email format"

        # Instagram URL format (basic check)
        if data.get("instagram_url") and not data["instagram_url"].startswith("http"):
            errors["instagram_url"] = "Instagram URL must start with http(s)://"

        # Screenshot must be base64 (very basic check)
        if data.get("screenshot") and not isinstance(data["screenshot"], str):
            errors["screenshot"] = "Screenshot must be base64 string"

        return (len(errors) == 0, errors)


# --------------------------------