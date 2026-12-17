output "cognito_user_pool_id" {
  value = module.identity.user_pool_id
}

output "cognito_app_client_id" {
  value = module.identity.app_client_id
}

output "cognito_issuer" {
  value = module.identity.issuer
}

output "cognito_hosted_ui_base_url" {
  value = module.identity.hosted_ui_base_url
}
