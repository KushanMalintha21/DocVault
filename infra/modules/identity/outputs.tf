output "user_pool_id" {
  description = "Value for COGNITO_USER_POOL_ID. A public identifier, not a secret."
  value       = aws_cognito_user_pool.this.id
}

output "app_client_id" {
  description = "Value for COGNITO_APP_CLIENT_ID. A public identifier, not a secret."
  value       = aws_cognito_user_pool_client.web.id
}

output "issuer" {
  description = "Token issuer (iss claim). The JWKS is at <issuer>/.well-known/jwks.json."
  value       = "https://cognito-idp.${data.aws_region.current.region}.amazonaws.com/${aws_cognito_user_pool.this.id}"
}

output "hosted_ui_base_url" {
  description = "Base URL of the Hosted UI and the OAuth endpoints (/oauth2/authorize, /oauth2/token, /logout)."
  value       = "https://${aws_cognito_user_pool_domain.this.domain}.auth.${data.aws_region.current.region}.amazoncognito.com"
}
