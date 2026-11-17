using System.Collections.Generic;

namespace Demo.Services
{
    public class OrderService
    {
        private readonly Dictionary<int, Order> _orders = new Dictionary<int, Order>();

        public Order Find(int id) => _orders[id];

        public void Save(Order order)
        {
            _orders[order.Id] = order;
        }
    }
}
