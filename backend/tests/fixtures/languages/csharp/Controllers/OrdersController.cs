using System;
using Demo.Services;
using Microsoft.AspNetCore.Mvc;

namespace Demo.Controllers
{
    /// <summary>Order endpoints.</summary>
    [ApiController]
    [Route("api/orders")]
    public class OrdersController : ControllerBase
    {
        private readonly OrderService _service = new OrderService();

        [HttpGet("{id}")]
        public IActionResult Get(int id)
        {
            return Ok(_service.Find(id));
        }

        [HttpPost]
        public IActionResult Create(Order order)
        {
            var key = Environment.GetEnvironmentVariable("ORDERS_KEY");
            _service.Save(order);
            return Created("", order);
        }
    }
}
