// Controller pengguna ASP.NET.
using System;
using Microsoft.AspNetCore.Mvc;

namespace Demo.Controllers
{
    [ApiController]
    [Route("api/[controller]")]
    public class UsersController : ControllerBase
    {
        private readonly string _conn = "x";
        public string Name { get; set; }

        public UsersController(string conn)
        {
            _conn = conn;
        }

        /// <summary>Ambil semua pengguna.</summary>
        [HttpGet("list")]
        public IActionResult List(int limit)
        {
            return Ok();
        }

        [HttpPost]
        public async Task<IActionResult> Create(UserDto dto) => Ok();
    }

    public enum Role { Admin, User }
}
