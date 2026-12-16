# Model pengguna.
class User < ApplicationRecord
  ROLES = %w[admin user].freeze
  attr_accessor :nickname

  # Nama lengkap.
  def full_name
    "#{first} #{last}"
  end

  private

  def secret_token
    "x"
  end
end
