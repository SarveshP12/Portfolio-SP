package com.demo;

import com.demo.service.UserService;
import java.util.List;
import org.springframework.web.bind.annotation.*;

/** REST endpoints for users. */
@RestController
@RequestMapping("/api/users")
public class UserController extends BaseController {
    private final UserService service = new UserService();

    @GetMapping("/{id}")
    public User get(@PathVariable long id) {
        return service.findUser(id);
    }

    @PostMapping
    public User create(@RequestBody User user) {
        validate(user);
        String region = System.getenv("APP_REGION");
        return service.save(user);
    }

    private void validate(User user) {
        if (user == null) throw new IllegalArgumentException("user");
    }
}
