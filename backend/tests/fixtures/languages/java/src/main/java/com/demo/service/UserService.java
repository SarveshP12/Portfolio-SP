package com.demo.service;

import java.util.HashMap;
import java.util.Map;

public class UserService {
    private final Map<Long, User> store = new HashMap<>();

    public User findUser(long id) {
        return store.get(id);
    }

    public User save(User user) {
        store.put(user.getId(), user);
        return user;
    }
}
