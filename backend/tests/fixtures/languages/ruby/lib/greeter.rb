module Demo
end

class Greeter
  def initialize(greeting)
    @greeting = greeting || 'Hello'
  end

  def greet(name)
    "#{@greeting}, #{name}"
  end
end
