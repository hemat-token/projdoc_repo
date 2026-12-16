<?php
require_once 'db.php';

class UserController {
    public function show($id) {
        $name = $_GET['name'];
        $q = "SELECT * FROM users WHERE id = 1";
        return $q;
    }
}

function helper_fmt($x) { return $x; }
