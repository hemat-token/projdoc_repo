# Daftar route aplikasi Rails.
Rails.application.routes.draw do
  get '/health', to: 'health#show'
  post '/login', to: 'sessions#create'
  resources :users
end
