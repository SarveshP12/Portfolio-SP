require 'sinatra'
require_relative 'lib/greeter'

# Greets visitors.
class App < Sinatra::Base
  get '/hello' do
    Greeter.new(ENV['GREETING']).greet(params[:name])
  end

  post '/echo' do
    format_body(request.body.read)
  end

  def format_body(body)
    body.strip
  end
end
